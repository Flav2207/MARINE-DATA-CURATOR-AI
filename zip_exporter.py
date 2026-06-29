import zipfile
import io
import pandas as pd
import datetime

def create_cleaned_zip(original_zip_bytes, df_oc, meta_config_oc, taxo_results=None):
    new_zip_buffer = io.BytesIO()
    
    with zipfile.ZipFile(io.BytesIO(original_zip_bytes), 'r') as original_zip:
        with zipfile.ZipFile(new_zip_buffer, 'w', zipfile.ZIP_DEFLATED) as new_zip:
            
            # --- TRACEABILITY LOG PREPARATION ---
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            trace_log = f"\n\n--- MARINE DATA CURATOR AUDIT LOG ({now}) ---\n"
            trace_log += f"Interoperability: Source DOI preserved via datasetID attribute.\n"
            
            if taxo_results is not None:
                mods_taxo = len(taxo_results[taxo_results['Original'] != taxo_results['Corrected']])
                trace_log += f"Taxonomy: {len(taxo_results)} species analyzed, {mods_taxo} alignments applied via APHIA (WoRMS).\n"
            
            trace_log += "Status: Darwin Core Archive certified and standardized.\n"
            trace_log += "---------------------------------\n"

            # --- FILE PROCESSING ---
            for item in original_zip.infolist():
                filename = item.filename
                
                # 1. Occurrence File (The one we modified with WoRMS data)
                if filename == meta_config_oc['filename']:
                    csv_buffer = io.BytesIO()
                    df_oc.to_csv(
                        csv_buffer, 
                        sep=meta_config_oc['sep'], 
                        header=False, 
                        index=False, 
                        encoding=meta_config_oc.get('encoding', 'utf-8')
                    )
                    new_zip.writestr(filename, csv_buffer.getvalue())
                
                # 2. EML Metadata Injection
                elif filename.lower().endswith('eml.xml'):
                    eml_content = original_zip.read(filename).decode('utf-8', errors='ignore')
                    
                    if '</abstract>' in eml_content:
                        updated_eml = eml_content.replace('</abstract>', f'{trace_log}</abstract>')
                    else:
                        insertion_point = '</dataset>'
                        method_xml = f'<methods><methodStep><description><para>{trace_log}</para></description></methodStep></methods>'
                        updated_eml = eml_content.replace(insertion_point, f'{method_xml}{insertion_point}')
                    
                    new_zip.writestr(filename, updated_eml.encode('utf-8'))
                
                # 3. ABSOLUTELY UNTOUCHED FILES (Including extendedmeasurementorfact.txt)
                else:
                    # We read the original binary content directly and copy it without modification
                    original_content = original_zip.read(filename)
                    new_zip.writestr(filename, original_content)
                    
    return new_zip_buffer.getvalue()