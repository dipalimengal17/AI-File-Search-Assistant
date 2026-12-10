# Lumen Search — AI Based Desktop File Search Assistant

A local first desktop application for finding TXT, PDF, DOCX, and PPTX files by describing their content. The interface is built with CustomTkinter; SQLite stores account data, document metadata, chunks, embeddings, settings, and history. Search and embedding inference run locally. No paid AI API is used.

## Run it

Requires Python 3.12 or newer. On a fresh machine:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m file_search_assistant.app
```

The first indexing/search operation downloads `sentence-transformers/all-MiniLM-L6-v2` if it is not cached. The model runs on CPU by default and then works offline. On Linux, Tk support must be installed by the OS (often `python3-tk`). The database is created at `~/.local_file_search/assistant.sqlite3`; set `LOCAL_FILE_SEARCH_HOME` to change its location.

## Demonstration flow

1. Create an account and sign in.
2. Choose **Index Folder**, select a folder containing class notes and documents, and start indexing.
3. Wait for the progress panel to report completion. Unsupported files are counted as skipped; unreadable documents are counted as failed.
4. Open **AI Search** and search with a description, such as “notes explaining database normalization”. Filter by document type if useful.
5. Select a result to view its excerpt and open the original file or containing folder.
6. Show **My Files**, **Search History**, and **Settings** to demonstrate account isolation, index management, and the local model status.

## Search and indexing design

The model produces a normalized 384 dimensional vector for each text chunk and query. Cosine similarity provides the main relevance signal. Filename overlap and exact terms in a chunk refine the score; they cannot create a result for a document without indexed text. Results are deduplicated by document, retaining its strongest matching chunk. The shown percentage is the weighted ranking score, not a calibrated probability.

Text is split at sentence and paragraph boundaries where possible, with a 400 character target and 80 character overlap. Character based chunks keep each passage small enough for quick local indexing while retaining nearby context across boundaries; overlap reduces the chance of splitting a useful phrase. Both values can be changed in Settings and apply to new or updated files. Existing chunks are not regenerated until those files change.

Indexing extracts text in read-only mode, hashes original bytes with SHA-256, and reuses existing vectors when content and file metadata are unchanged. TXT encoding fallbacks, PDF page extraction, DOCX paragraphs/tables, and PPTX slide/table extraction are supported. Scanned PDF OCR is not included. No original document is altered or removed by index management.

## Development

Modules are split by responsibility: `database`, `readers`, `chunker`, `embeddings`, `indexer`, `search`, and `app`. Run the test suite after installing development dependencies with:

```bash
python -m pip install -e '.[dev]'
pytest
```

