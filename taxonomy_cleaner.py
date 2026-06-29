import pyworms
import google.generativeai as genai
import json
import re
import os
import difflib 

class TaxonomyCleaner:
    def __init__(self, api_key, context="Marine Species"):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('models/gemini-1.5-flash')
        self.context = context
        self.kb_file = "knowledge_base.json"
        self.knowledge_base = self.load_knowledge()

    def load_knowledge(self):
        if os.path.exists(self.kb_file):
            try:
                with open(self.kb_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def save_knowledge(self, raw_name, clean_name, aphia_id):
        if raw_name not in self.knowledge_base:
            self.knowledge_base[raw_name] = {"clean_name": clean_name, "aphia_id": aphia_id}
            try:
                with open(self.kb_file, 'w', encoding='utf-8') as f:
                    json.dump(self.knowledge_base, f, indent=4)
            except:
                pass

    def clean_canonical_name(self, name):
        try:
            prompt = (f"Extract the clean scientific name from: '{name}'. "
                      "Remove authors, years, and parentheses. "
                      "Example: 'Physeter macrocephalus (Linnaeus, 1758)' -> 'Physeter macrocephalus'. "
                      "Return ONLY the scientific name.")
            response = self.model.generate_content(prompt)
            return response.text.strip().replace('*', '')
        except:
            clean = re.sub(r'\(.*?\)', '', name) 
            clean = re.sub(r'\d{4}', '', clean)
            return clean.replace(',', '').strip()

    def validate(self, raw_name):
        if not raw_name or str(raw_name).lower() in ['nan', 'na', '']:
            return None, None, 0

        if raw_name in self.knowledge_base:
            clean_name = self.knowledge_base[raw_name]['clean_name']
            aphia_id = self.knowledge_base[raw_name]['aphia_id']
            return clean_name, aphia_id, self.calculate_confidence(raw_name, clean_name, aphia_id)

        search_name = raw_name
        if len(str(raw_name).strip()) <= 4:
            try:
                prompt = f"In the context of: '{self.context}', what is the full scientific name for the code '{raw_name}'? Return ONLY the name."
                search_name = self.model.generate_content(prompt).text.strip().replace('*', '')
            except: 
                pass

        pure_name = self.clean_canonical_name(search_name)
        final_name = raw_name
        final_aphia = None
        
        try:
            # Re-enabling strict marine filter for WoRMS validation
            results = pyworms.aphiaRecordsByMatchNames([pure_name], marine_only=True)
            if not (results and results[0]):
                results = pyworms.aphiaRecordsByFuzzyMatch(pure_name, marine_only=True)
                
            if results and results[0]:
                match = results[0][0]
                final_aphia = match.get('AphiaID')
                valid_name = match.get('valid_name')
                
                if valid_name and valid_name.lower() in str(raw_name).lower():
                    final_name = raw_name
                else:
                    final_name = valid_name if valid_name else match.get('scientificname')
        except: 
            pass

        confidence = self.calculate_confidence(raw_name, final_name, final_aphia)
        
        if final_aphia:
            self.save_knowledge(raw_name=raw_name, clean_name=final_name, aphia_id=final_aphia)
            
        return final_name, final_aphia, confidence

    def calculate_confidence(self, raw_name, final_name, aphia_id):
        if not aphia_id:
            return 0
            
        raw_s = str(raw_name).lower().strip()
        final_s = str(final_name).lower().strip()

        if final_s in raw_s or raw_s in final_s or raw_s == final_s:
            return 100

        sim = difflib.SequenceMatcher(None, raw_s, final_s).ratio()
        return round(sim * 100)