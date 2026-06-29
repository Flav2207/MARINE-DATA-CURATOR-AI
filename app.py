import streamlit as st
import pandas as pd
import mysql.connector
import zipfile
import re
import time
import xml.etree.ElementTree as ET
import google.generativeai as genai
from taxonomy_cleaner import TaxonomyCleaner
from zip_exporter import create_cleaned_zip

# --- CONFIGURATION & UI ---
st.set_page_config(page_title="Marine Data Curator Pro", layout="wide")
st.title("Marine Data Curator AI")
st.markdown("""
Scientific Curation Platform:
- **Taxonomy**: GBIF/OBIS standardization via WoRMS (APHIA ID)
- **Governance**: DOI traceability and certified DwC-A export
""")

# State Initialization
for key in ['taxo_results', 'df_oc', 'meta_config', 'eml_context', 'uploaded_zip_bytes', 'dataset_doi']:
    if key not in st.session_state: 
        st.session_state[key] = None
if 'dataset_title' not in st.session_state: 
    st.session_state.dataset_title = "Marine Dataset"
if "messages" not in st.session_state: 
    st.session_state.messages = []

# --- UTILITY FUNCTIONS ---
def display_metrics(df, matched_col, original_col, corrected_col, label_total):
    c1, c2, c3 = st.columns(3)
    c1.metric(label_total, len(df))
    reliability = (df[matched_col].notna().sum() / len(df) * 100) if len(df) > 0 else 0
    c2.metric("Repository Reliability", f"{reliability:.1f}%")
    mods = len(df[df[original_col] != df[corrected_col]])
    c3.metric("AI Modifications", mods)

def parse_dwc_meta(xml_content):
    root = ET.fromstring(xml_content)
    ns = {'dwc': 'http://rs.tdwg.org/dwc/text/'}
    target = None
    for section in root.findall('.//dwc:core', ns) + root.findall('.//dwc:extension', ns):
        if any(f.attrib.get('term').endswith('scientificName') for f in section.findall('dwc:field', ns)):
            target = section
            break
    if not target: 
        return None, None
    config = {
        "filename": target.find('dwc:files/dwc:location', ns).text,
        "sep": target.attrib.get('fieldsTerminatedBy', '\t').replace('\\t', '\t'),
        "encoding": target.attrib.get('encoding', 'utf-8'),
        "skip": int(target.attrib.get('ignoreHeaderLines', 0))
    }
    mapping = {int(f.attrib.get('index')): f.attrib.get('term').split('/')[-1].split('#')[-1] for f in target.findall('dwc:field', ns)}
    return config, mapping

# --- SIDEBAR ---
with st.sidebar:
    st.header("System Configuration")
    api_key = st.text_input("Gemini API Key", type="password")
    st.divider()

    db_config = {'host': "localhost", 'user': "root", 'password': "", 'database': "marine_curation"}
    if st.button("Test Database Connection"):
        try:
            conn = mysql.connector.connect(**db_config)
            st.success("Connection established successfully.")
            conn.close()
        except Exception as e:
            st.error(f"Connection error: {e}")

# --- 1. DATA INGESTION ---
st.write("### 1. Load DwC-A Archive")
uploaded_zip = st.file_uploader("Import ZIP Archive (DwC-A)", type="zip")

if uploaded_zip:
    st.session_state.uploaded_zip_bytes = uploaded_zip.getvalue()
    with zipfile.ZipFile(uploaded_zip, 'r') as z:
        files = z.namelist()
        meta_f = next((f for f in files if f.lower() == 'meta.xml'), None)
        eml_f = next((f for f in files if f.lower().endswith('eml.xml')), None)

        if meta_f:
            with z.open(meta_f) as f:
                config, mapping = parse_dwc_meta(f.read())
                st.session_state.meta_config = config
                if config and config['filename'] in files:
                    with z.open(config['filename']) as data_f:
                        df = pd.read_csv(data_f, sep=config['sep'], encoding=config['encoding'], skiprows=config['skip'], header=None, low_memory=False)
                        st.session_state.df_oc = df.rename(columns=mapping)

        if eml_f:
            with z.open(eml_f) as f:
                content = f.read().decode('utf-8', errors='ignore')
                
                # --- DOI Extraction ---
                doi_match = re.search(r'packageId="(doi:10\.[^"]+)"', content)
                if not doi_match:
                    doi_match = re.search(r'<alternateIdentifier[^>]*>(doi:10\.[^<]+)</alternateIdentifier>', content, re.I)
                st.session_state.dataset_doi = doi_match.group(1) if doi_match else "Not found (Missing DOI)"
                
                title = re.search(r'<title[^>]*>(.*?)</title>', content, re.I|re.S)
                st.session_state.dataset_title = f"{re.sub(r'<[^>]*>', '', title.group(1)) if title else 'Unknown'}"
                clean_eml = re.sub(r'<[^>]+>', ' ', content)
                clean_eml = re.sub(r'\s+', ' ', clean_eml).strip()
                st.session_state.eml_context = clean_eml[:30000]

if st.session_state.df_oc is not None:
    if st.session_state.dataset_doi and st.session_state.dataset_doi != "Not found (Missing DOI)":
        st.session_state.df_oc['datasetID'] = st.session_state.dataset_doi

    st.success("DwC-A Archive loaded successfully.")
    st.info(f"**Source DOI:** {st.session_state.dataset_doi}  |  **Metadata Context:** {st.session_state.dataset_title}")

    tab1, tab2 = st.tabs(["Taxonomic Curation (WoRMS)", "Expert AI Assistant"])

    # --- TAB 1: TAXONOMY ---
    with tab1:
        if st.button("Run Taxonomic Curation"):
            if api_key:
                cleaner = TaxonomyCleaner(api_key, context=st.session_state.dataset_title)
                names = st.session_state.df_oc['scientificName'].dropna().unique()
                results, pb = [], st.progress(0)
                for i, n in enumerate(names):
                    success = False
                    while not success:
                        try:
                            corr, aphia, conf = cleaner.validate(n)
                            success = True
                        except Exception as e:
                            if "429" in str(e): time.sleep(2)
                            else: raise e
                    
                    link = f"https://www.marinespecies.org/aphia.php?p=taxdetails&id={aphia}" if aphia else None
                    
                    if conf >= 80: base = "🟢"
                    elif conf >= 50: base = "🟡"
                    else: base = "🔴"
                    status = f"{base} 🔵" if corr != n else base
                    
                    results.append({"Status": status, "Original": n, "Corrected": corr, "APHIA ID": aphia, "WoRMS Link": link, "Identification Score (%)": conf})
                    pb.progress((i + 1) / len(names))
                    time.sleep(0.1) 
                st.session_state.taxo_results = pd.DataFrame(results)

        if st.session_state.taxo_results is not None:
            display_metrics(st.session_state.taxo_results, 'APHIA ID', 'Original', 'Corrected', "Unique Species")
            edited_taxo = st.data_editor(st.session_state.taxo_results, use_container_width=True, column_config={
                "WoRMS Link": st.column_config.LinkColumn("WoRMS Link", display_text="WoRMS"),
                "Identification Score (%)": st.column_config.ProgressColumn("Reliability", format="%d %%", min_value=0, max_value=100)
            })
            if edited_taxo is not None:
                t_map = dict(zip(edited_taxo['Original'], edited_taxo['Corrected']))
                l_map = dict(zip(edited_taxo['Original'], edited_taxo['APHIA ID']))
                for idx, r in st.session_state.df_oc.iterrows():
                    orig = str(r.get('scientificName', ''))
                    if orig in t_map:
                        st.session_state.df_oc.at[idx, 'scientificName'] = t_map[orig]
                        st.session_state.df_oc.at[idx, 'scientificNameID'] = f"urn:lsid:marinespecies.org:taxname:{l_map[orig]}" if pd.notna(l_map[orig]) else ""

    # --- TAB 2: CONTEXTUAL AI ---
    with tab2:
        st.write("### Contextual AI Assistant (Based on EML)")
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]): st.markdown(msg["content"])
            
        if prompt := st.chat_input("Ask a question about the protocol or context (EML)..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("assistant"):
                if api_key:
                    try:
                        genai.configure(api_key=api_key)
                        available_models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
                        
                        if 'models/gemini-1.5-flash' in available_models: model_name = 'gemini-1.5-flash'
                        elif 'models/gemini-1.5-flash-latest' in available_models: model_name = 'gemini-1.5-flash-latest'
                        else: model_name = available_models[0].replace('models/', '')

                        model = genai.GenerativeModel(model_name)
                        response = model.generate_content(f"Expert curation context EML: {st.session_state.eml_context[:10000]}. Question: {prompt}")
                        st.markdown(response.text)
                        st.session_state.messages.append({"role": "assistant", "content": response.text})
                    except Exception as e: 
                        st.error(f"AI Error: {e}")
                else:
                    st.warning("Please enter an API key in the left sidebar menu.")

    # --- EXPORT & SYNC ---
    st.divider()
    st.write("### 2. Export and Synchronization")
    
    st.subheader("Governance Report")
    if st.session_state.taxo_results is not None:
        st.info("""
        ✅ **DOI Traceability:** Integrated
        ✅ **Interoperability:** APHIA Alignment (WoRMS)
        ✅ **Export Log:** Injected into the final XML metadata
        """)
    
    c_exp, c_sql = st.columns(2)
    with c_exp:
        if st.button("Generate Final Archive (ZIP)", use_container_width=True):
            zip_data = create_cleaned_zip(
                st.session_state.uploaded_zip_bytes, 
                st.session_state.df_oc, 
                st.session_state.meta_config, 
                st.session_state.taxo_results
            )
            st.download_button("⬇ Download Processed File", data=zip_data, file_name="cleaned_marine_data.zip", mime="application/zip")
            
    with c_sql:
        if st.button(" Synchronize with MySQL", use_container_width=True):
            try:
                db = mysql.connector.connect(**db_config)
                cursor = db.cursor()
                cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
                for table in ["Occurrence", "Event"]: 
                    cursor.execute(f"TRUNCATE TABLE {table}")
                
                for _, r in st.session_state.df_oc.iterrows():
                    evt_id = str(r.get('eventID') or r.get('id', 'EVT_001'))
                    occ_id = str(r.get('occurrenceID', 'ID_ERR'))
                    cursor.execute("INSERT IGNORE INTO Event (eventID, eventDate) VALUES (%s, %s)", (evt_id, r.get('eventDate')))
                    cursor.execute("INSERT INTO Occurrence (occurrenceID, eventID, scientificName, scientificNameID, kingdom) VALUES (%s, %s, %s, %s, %s)",
                        (occ_id, evt_id, str(r.get('scientificName', '')), str(r.get('scientificNameID', '')), str(r.get('kingdom', 'Animalia'))))
                
                db.commit()
                cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
                db.close()
                st.success("✅ Database synchronized successfully.")
            except Exception as e: 
                st.error(f"❌ SQL Error: {e}")