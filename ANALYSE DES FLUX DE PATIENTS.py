import pandas as pd
import numpy as np
from datetime import datetime
import json
import pm4py
from pm4py.objects.log.util import dataframe_utils
from pm4py.objects.conversion.log import converter as log_converter
from pm4py.algo.discovery.alpha import algorithm as alpha_miner
from pm4py.algo.discovery.dfg import algorithm as dfg_discovery
from pm4py.statistics.traces.generic.log import case_statistics

class PatientFlowAnalyzer:
    """
    Analyseur de flux de patients pour le service d'Urologie
    IMT Mines Albi - Test de recrutement
    
    Utilise PM4Py pour le process mining des parcours patients
    Conforme aux technologies demandées pour le stage
    """
    
    def __init__(self, file_path):
        """
        Initialise l'analyseur avec le fichier de données
        
        Args:
            file_path (str): Chemin vers le fichier Excel Log_Patient_URO_12112015.xlsx
        """
        self.file_path = file_path
        self.df = None
        self.event_log = None
        self.patient_stays = {}
        self.dfg = None  # Directly-Follows Graph pour process mining
        
    def load_data(self):
        """Charge les données du fichier Excel"""
        print("📂 Chargement des données...")
        
        # Lire le fichier Excel
        self.df = pd.read_excel(self.file_path)
        
        # Renommer les colonnes pour plus de clarté
        self.df.columns = ['ID', 'Timestamp_start', 'Timestamp_end', 'Category', 'Activity', 'Staff']
        
        print(f"✅ {len(self.df)} enregistrements chargés")
        print(f"✅ {self.df['ID'].nunique()} patients uniques identifiés")
        
        return self.df
    
    def convert_timestamps(self):
        """Convertit les timestamps en format datetime"""
        print("\n⏰ Conversion des horodatages...")
        
        # Convertir les colonnes de timestamps
        self.df['Timestamp_start'] = pd.to_datetime(self.df['Timestamp_start'], 
                                                     format='%d/%m/%Y %H:%M:%S', 
                                                     errors='coerce')
        self.df['Timestamp_end'] = pd.to_datetime(self.df['Timestamp_end'], 
                                                   format='%d/%m/%Y %H:%M:%S', 
                                                   errors='coerce')
        
        print("✅ Timestamps convertis")
    
    def prepare_event_log(self):
        """
        Prépare les données au format PM4Py Event Log
        Conforme aux standards de process mining
        """
        print("\n🔄 Préparation de l'event log pour PM4Py...")
        
        # Créer un DataFrame au format PM4Py
        # PM4Py nécessite: case:concept:name, concept:name, time:timestamp
        log_df = self.df[['ID', 'Activity', 'Timestamp_start']].copy()
        log_df = log_df.dropna(subset=['Timestamp_start'])
        
        # Renommer les colonnes selon les standards PM4Py
        log_df.columns = ['case:concept:name', 'concept:name', 'time:timestamp']
        
        # Trier par case et timestamp
        log_df = log_df.sort_values(['case:concept:name', 'time:timestamp'])
        
        # Convertir en Event Log PM4Py
        log_df = dataframe_utils.convert_timestamp_columns_in_df(log_df)
        self.event_log = log_converter.apply(log_df)
        
        print(f"✅ Event log créé avec {len(log_df)} événements")
        
        return self.event_log
    
    def discover_process_model(self):
        """
        Découvre le modèle de processus avec PM4Py
        Utilise l'algorithme Directly-Follows Graph (DFG)
        """
        print("\n🔍 Découverte du modèle de processus (Process Mining)...")
        
        if self.event_log is None:
            self.prepare_event_log()
        
        # Découvrir le Directly-Follows Graph
        self.dfg = dfg_discovery.apply(self.event_log)
        
        print(f"✅ Modèle DFG découvert avec {len(self.dfg)} transitions")
        
        # Afficher les transitions les plus fréquentes
        print("\n📊 Top 10 des transitions les plus fréquentes:")
        sorted_dfg = sorted(self.dfg.items(), key=lambda x: x[1], reverse=True)[:10]
        for (source, target), freq in sorted_dfg:
            print(f"   {source} → {target}: {freq} fois")
        
        return self.dfg
        
    def calculate_patient_stays(self):
        """Calcule le temps de séjour de chaque patient"""
        print("\n📊 Calcul des temps de séjour...")
        
        # Grouper par patient
        for patient_id in self.df['ID'].unique():
            patient_data = self.df[self.df['ID'] == patient_id].copy()
            
            # Trouver l'entrée (premier timestamp) et la sortie (dernier timestamp)
            entry_times = patient_data['Timestamp_start'].dropna()
            exit_times = patient_data['Timestamp_end'].dropna()
            
            if len(entry_times) > 0 and len(exit_times) > 0:
                entry_time = entry_times.min()
                exit_time = exit_times.max()
                
                # Calculer la durée en minutes
                duration = (exit_time - entry_time).total_seconds() / 60
                
                self.patient_stays[patient_id] = {
                    'entry_time': entry_time,
                    'exit_time': exit_time,
                    'duration_minutes': duration,
                    'duration_hours': duration / 60,
                    'activities_count': len(patient_data)
                }
        
        print(f"✅ Temps de séjour calculés pour {len(self.patient_stays)} patients")
        
    def find_longest_stay_patient(self):
        """
        Identifie le patient avec le temps de séjour le plus long
        
        Returns:
            tuple: (patient_id, patient_info)
        """
        print("\n🔍 Recherche du patient avec le temps de séjour le plus long...")
        
        if not self.patient_stays:
            print("❌ Erreur: Calculez d'abord les temps de séjour")
            return None, None
        
        # Trouver le patient avec la durée maximale
        longest_patient_id = max(self.patient_stays, 
                                key=lambda x: self.patient_stays[x]['duration_minutes'])
        longest_patient_info = self.patient_stays[longest_patient_id]
        
        print(f"\n{'='*70}")
        print(f"🏆 PATIENT AVEC LE TEMPS DE SÉJOUR LE PLUS LONG")
        print(f"{'='*70}")
        print(f"ID Patient: {longest_patient_id}")
        print(f"Heure d'entrée: {longest_patient_info['entry_time'].strftime('%d/%m/%Y %H:%M:%S')}")
        print(f"Heure de sortie: {longest_patient_info['exit_time'].strftime('%d/%m/%Y %H:%M:%S')}")
        print(f"Durée de séjour: {longest_patient_info['duration_minutes']:.2f} minutes")
        print(f"                  ({longest_patient_info['duration_hours']:.2f} heures)")
        print(f"Nombre d'activités: {longest_patient_info['activities_count']}")
        print(f"{'='*70}\n")
        
        return longest_patient_id, longest_patient_info
    
    def get_patient_pathway(self, patient_id):
        """
        Récupère le parcours détaillé d'un patient
        
        Args:
            patient_id: Identifiant du patient
            
        Returns:
            DataFrame: Parcours du patient avec toutes les activités
        """
        print(f"\n🗺️  PARCOURS DÉTAILLÉ DU PATIENT {patient_id}")
        print(f"{'='*80}")
        
        patient_pathway = self.df[self.df['ID'] == patient_id].copy()
        patient_pathway = patient_pathway.sort_values('Timestamp_start')
        patient_pathway.reset_index(drop=True, inplace=True)
        
        # Afficher le parcours
        for idx, row in patient_pathway.iterrows():
            start = row['Timestamp_start'].strftime('%H:%M:%S') if pd.notna(row['Timestamp_start']) else 'N/A'
            end = row['Timestamp_end'].strftime('%H:%M:%S') if pd.notna(row['Timestamp_end']) else 'N/A'
            
            # Calculer la durée de l'activité
            duration = ''
            if pd.notna(row['Timestamp_start']) and pd.notna(row['Timestamp_end']):
                dur_minutes = (row['Timestamp_end'] - row['Timestamp_start']).total_seconds() / 60
                duration = f"({dur_minutes:.1f} min)"
            
            print(f"{idx+1:2d}. [{start} → {end}] {duration:12s} | {row['Activity']}")
            if pd.notna(row['Staff']) and row['Staff'] != '':
                print(f"     └─ Staff: {row['Staff']}")
        
        print(f"{'='*80}\n")
        
        return patient_pathway
    
    @staticmethod
    def clean_for_json(data):
        """
        Nettoie récursivement les données pour JSON
        Convertit les types NumPy/Pandas en types Python natifs
        """
        if isinstance(data, dict):
            return {k: PatientFlowAnalyzer.clean_for_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [PatientFlowAnalyzer.clean_for_json(item) for item in data]
        elif isinstance(data, (np.integer, np.int64, np.int32)):
            return int(data)
        elif isinstance(data, (np.floating, np.float64, np.float32)):
            return float(data)
        elif pd.isna(data):
            return None
        elif isinstance(data, (pd.Timestamp, datetime)):
            return data.strftime('%d/%m/%Y %H:%M:%S')
        return data
    
    def export_pathway_for_web(self, patient_id, output_file='pathway_data.json'):
        """
        Exporte le parcours patient au format JSON pour l'interface web
        Structure: nodes (nœuds) et edges (arcs) pour visualisation graphe
        
        Args:
            patient_id: ID du patient
            output_file: Nom du fichier JSON de sortie
        """
        print(f"\n💾 Export du parcours pour l'interface web...")
        
        pathway = self.df[self.df['ID'] == patient_id].copy()
        pathway = pathway.sort_values('Timestamp_start').reset_index(drop=True)
        
        # Créer la structure de données pour le graphe
        nodes = []
        edges = []
        
        for idx, row in pathway.iterrows():
            # Créer un nœud pour chaque activité
            node = {
                'id': int(idx + 1),  # ✅ Conversion explicite en int Python
                'label': str(row['Activity']),
                'category': str(row['Category']) if pd.notna(row['Category']) else None,
                'timestamp_start': row['Timestamp_start'].strftime('%d/%m/%Y %H:%M:%S') if pd.notna(row['Timestamp_start']) else None,
                'timestamp_end': row['Timestamp_end'].strftime('%d/%m/%Y %H:%M:%S') if pd.notna(row['Timestamp_end']) else None,
                'staff': str(row['Staff']) if pd.notna(row['Staff']) else None
            }
            
            # Calculer la durée de l'activité
            if pd.notna(row['Timestamp_start']) and pd.notna(row['Timestamp_end']):
                duration = (row['Timestamp_end'] - row['Timestamp_start']).total_seconds() / 60
                node['duration_minutes'] = float(round(duration, 2))  # ✅ Conversion en float Python
            
            nodes.append(node)
            
            # Créer un arc vers le nœud suivant
            if idx < len(pathway) - 1:
                edge = {
                    'from': int(idx + 1),  # ✅ Conversion explicite
                    'to': int(idx + 2)     # ✅ Conversion explicite
                }
                
                # Calculer le temps d'attente entre deux activités
                current_end = row['Timestamp_end']
                next_start = pathway.iloc[idx + 1]['Timestamp_start']
                
                if pd.notna(current_end) and pd.notna(next_start):
                    wait_time = (next_start - current_end).total_seconds() / 60
                    edge['wait_time_minutes'] = float(round(wait_time, 2))  # ✅ Conversion en float Python
                
                edges.append(edge)
        
        # Créer la structure complète
        graph_data = {
            'patient_id': str(patient_id),  # ✅ Conversion en string
            'entry_time': self.patient_stays[patient_id]['entry_time'].strftime('%d/%m/%Y %H:%M:%S'),
            'exit_time': self.patient_stays[patient_id]['exit_time'].strftime('%d/%m/%Y %H:%M:%S'),
            'total_duration_minutes': float(round(self.patient_stays[patient_id]['duration_minutes'], 2)),  # ✅ Conversion
            'nodes': nodes,
            'edges': edges
        }
        
        # ✅ Nettoyer les données avant la sérialisation JSON
        graph_data_clean = self.clean_for_json(graph_data)
        
        # Sauvegarder en JSON
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(graph_data_clean, f, ensure_ascii=False, indent=2)
        
        print(f"✅ Données exportées vers: {output_file}")
        print(f"   - {len(nodes)} nœuds")
        print(f"   - {len(edges)} arcs")
        
        return graph_data_clean
    
    def calculate_performance_indicators(self, patient_id):
        """
        Calcule les indicateurs de performance pour un patient
        Conforme aux livrables attendus (durées, transitions, goulets)
        """
        print(f"\n📈 INDICATEURS DE PERFORMANCE - Patient {patient_id}")
        print(f"{'='*70}")
        
        pathway = self.df[self.df['ID'] == patient_id].copy()
        pathway = pathway.sort_values('Timestamp_start').reset_index(drop=True)
        
        # 1. Temps total de séjour
        total_duration = self.patient_stays[patient_id]['duration_minutes']
        print(f"⏱️  Temps total de séjour: {total_duration:.2f} minutes ({total_duration/60:.2f}h)")
        
        # 2. Temps d'attente cumulé
        total_wait_time = 0
        wait_times = []
        
        for idx in range(len(pathway) - 1):
            current_end = pathway.iloc[idx]['Timestamp_end']
            next_start = pathway.iloc[idx + 1]['Timestamp_start']
            
            if pd.notna(current_end) and pd.notna(next_start):
                wait = (next_start - current_end).total_seconds() / 60
                if wait > 0:
                    wait_times.append(wait)
                    total_wait_time += wait
        
        print(f"⏳ Temps d'attente total: {total_wait_time:.2f} minutes")
        print(f"⏳ Temps d'attente moyen: {np.mean(wait_times) if wait_times else 0:.2f} minutes")
        
        # 3. Temps d'activité cumulé
        total_activity_time = 0
        activity_times = []
        
        for idx, row in pathway.iterrows():
            if pd.notna(row['Timestamp_start']) and pd.notna(row['Timestamp_end']):
                activity_duration = (row['Timestamp_end'] - row['Timestamp_start']).total_seconds() / 60
                activity_times.append(activity_duration)
                total_activity_time += activity_duration
        
        print(f"🔧 Temps d'activité total: {total_activity_time:.2f} minutes")
        
        # 4. Ratio temps utile / temps d'attente
        if total_wait_time > 0:
            ratio = total_activity_time / total_wait_time
            print(f"📊 Ratio activité/attente: {ratio:.2f}")
        
        # 5. Identifier le goulet d'étranglement (plus long temps d'attente)
        if wait_times:
            max_wait_idx = np.argmax(wait_times)
            bottleneck_activity = pathway.iloc[max_wait_idx]['Activity']
            print(f"🚧 Goulet d'étranglement: après '{bottleneck_activity}' ({wait_times[max_wait_idx]:.2f} min d'attente)")
        
        print(f"{'='*70}\n")
        
        return {
            'total_duration': total_duration,
            'total_wait_time': total_wait_time,
            'total_activity_time': total_activity_time,
            'wait_times': wait_times,
            'activity_times': activity_times
        }
    
    def generate_summary_statistics(self):
        """Génère des statistiques récapitulatives"""
        print("\n📈 STATISTIQUES GLOBALES")
        print(f"{'='*70}")
        
        durations = [info['duration_minutes'] for info in self.patient_stays.values()]
        
        print(f"Nombre total de patients: {len(self.patient_stays)}")
        print(f"Temps de séjour moyen: {np.mean(durations):.2f} min ({np.mean(durations)/60:.2f}h)")
        print(f"Temps de séjour médian: {np.median(durations):.2f} min ({np.median(durations)/60:.2f}h)")
        print(f"Temps de séjour minimum: {np.min(durations):.2f} min ({np.min(durations)/60:.2f}h)")
        print(f"Temps de séjour maximum: {np.max(durations):.2f} min ({np.max(durations)/60:.2f}h)")
        print(f"Écart-type: {np.std(durations):.2f} minutes")
        print(f"{'='*70}\n")
    
    def run_complete_analysis(self):
        """Exécute l'analyse complète avec process mining"""
        print("\n" + "="*80)
        print("🏥 ANALYSE DES FLUX DE PATIENTS - SERVICE D'UROLOGIE")
        print("    IMT Mines Albi - Centre de Génie Industriel")
        print("    Date des données: 12/11/2015")
        print("    Utilisation de PM4Py pour le process mining")
        print("="*80 + "\n")
        
        # 1. Charger les données
        self.load_data()
        
        # 2. Convertir les timestamps
        self.convert_timestamps()
        
        # 3. Préparer l'event log pour PM4Py
        self.prepare_event_log()
        
        # 4. Découvrir le modèle de processus
        self.discover_process_model()
        
        # 5. Calculer les temps de séjour
        self.calculate_patient_stays()
        
        # 6. Statistiques globales
        self.generate_summary_statistics()
        
        # 7. Trouver le patient avec le séjour le plus long
        longest_patient_id, longest_patient_info = self.find_longest_stay_patient()
        
        # 8. Afficher son parcours détaillé
        if longest_patient_id:
            pathway = self.get_patient_pathway(longest_patient_id)
            
            # 9. Calculer les indicateurs de performance
            perf_indicators = self.calculate_performance_indicators(longest_patient_id)
            
            # 10. Exporter pour l'interface web (JSON)
            graph_data = self.export_pathway_for_web(longest_patient_id)
            
            # 11. Sauvegarder aussi en CSV (backup)
            output_csv = f"parcours_patient_{longest_patient_id}.csv"
            pathway.to_csv(output_csv, index=False, encoding='utf-8-sig')
            print(f"💾 Parcours également sauvegardé en CSV: {output_csv}")
            
            return longest_patient_id, longest_patient_info, pathway, graph_data
        
        return None, None, None, None


# ============================================================================
# UTILISATION DU SCRIPT
# ============================================================================

if __name__ == "__main__":
    # Chemin vers votre fichier Excel
    FILE_PATH = "Log_Patient_URO_12112015.xlsx"
    
    # Créer l'analyseur
    analyzer = PatientFlowAnalyzer(FILE_PATH)
    
    # Lancer l'analyse complète
    longest_id, longest_info, pathway, graph_data = analyzer.run_complete_analysis()
    
    print("\n" + "="*80)
    print("✅ ANALYSE TERMINÉE !")
    print("="*80)
    print("\n📋 RÉPONSES AUX QUESTIONS:")
    print(f"Question 1: Patient avec le temps de séjour le plus long → {longest_id}")
    print(f"Question 2: Temps de séjour → {longest_info['duration_minutes']:.2f} minutes")
    print("Question 3: Structure du graphe orienté exportée en JSON")
    print("Question 4-5: Données prêtes pour la visualisation sur le plan")
    print("\n📁 Fichiers générés:")
    print("   - pathway_data.json (pour l'interface web)")
    print(f"   - parcours_patient_{longest_id}.csv (backup)")
    print("="*80)