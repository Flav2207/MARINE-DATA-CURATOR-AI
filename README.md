# MARINE-DATA-CURATOR-AI

**Marine Data Curator AI** is a scientific data curation and standardization platform designed for oceanographic datasets. It automates the validation of biological occurrence archives adhering to the **Darwin Core Archive (DwC-A)** international standard, ensuring data interoperability, academic traceability, and seamless database synchronization.

---

## Key Features

* **Taxonomic Alignment (WoRMS)**: Automatically cleanses, parses, and validates scientific names against the World Register of Marine Species (WoRMS) API, injecting official **APHIA IDs** and structural metadata into the tracking pipeline.
* **Smart Local Caching**: Implements a JSON-based knowledge base acting as a persistent local cache to optimize execution speed, minimize API token consumption, and remember manual overrides or fuzzy match corrections.
* **EML Metadata Enrichment & Governance**: Extracts source DOIs automatically and injects complete, formatted provenance logs inside the dataset's `eml.xml` abstract metadata upon export, guaranteeing academic data traceability.
* **Lossless eMoF Handling**: Repackages the updated occurrence files alongside the original `extendedmeasurementorfact.txt` assets, ensuring dependent physical/chemical data remain strictly untouched and pristine.
* **Relational Database Synchronization**: Features a native database mapping layer capable of sanitizing and synchronizing curated operational data instantly into local relational layouts (**MySQL**).

---

## Architecture & Tech Stack

* **Frontend Interface**: Streamlit (Python-based reactive web application)
* **Taxonomic Engine**: PyWorms (REST API Wrapper)
* **Data Core**: Pandas (High-performance structural processing)
* **Storage Layer**: Local JSON Cache + Relational MySQL Integration

---

## Project Structure

```text
├── app.py                  # Main Streamlit web application & reactive UI layout
├── taxonomy_cleaner.py     # WoRMS API consumer, string parsing, and JSON caching engine
├── zip_exporter.py         # DwC-A packaging engine with XML log injection pipeline
├── schema.sql              # Relational DDL script for setting up the local MySQL environment
└── knowledge_base.json     # Local cache registry containing resolved taxonomic records

---
```
## Quick Start

### 1. Prerequisites
Ensure you have Python 3.9+ and a local MySQL server (such as XAMPP, WAMP, or Docker) running on your machine.

### 2. Installation
Clone this repository and install the required library ecosystem:
```bash
pip install streamlit pandas mysql-connector-python pyworms google-generativeai
