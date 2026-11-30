# Project Source Assistant
 
A RAG assistant that answers questions from a project's source material in Finnish, with a citation for every claim. Citations follow the Oamk (Oulu University of Applied Sciences) referencing guide, which uses a Finnish variant of Harvard style.
 
Sources are often English-language academic papers, while the project/thesis itself is often written in Finnish. The assistant takes a question in Finnish, searches in English, and answers in Finnish with a source and page number after each claim.
 
## How it works
 
1. **Metadata** (`extract_metadata.py`): a language model reads the first pages of each PDF and returns the authors, year, publication and pages as structured JSON. From these, the script builds an in-text citation (e.g. `Mäkelä ym. 2021`) and a reference list entry in Oamk format.
2. **Indexing** (`add.py`): PDFs are read page by page and split into chunks of about 1,000 characters with a 200-character overlap. The chunks are embedded and stored in ChromaDB together with their source, page number and citation.
3. **Retrieval** (`ask.py`): the Finnish question is translated into a short English search query, and the five closest chunks are retrieved. Matches with a cosine distance above 0.70 are dropped.
4. **Answer**: the language model answers only from the retrieved chunks, in Finnish, and cites every claim in the form *(Korhonen & Vähä 2019, 46)*. If the sources do not contain the answer, it says so instead of guessing.
5. **UI** (`app.py`): a Streamlit app that also works in a phone browser.
## Setup
 
You need Python 3.10 or later and access to Azure OpenAI with one chat model deployment and one embedding model deployment. The model names can be changed in `ai.py`.
 
```powershell
git clone https://github.com/Sahid1981/opinnaytetyo-rag-avustaja.git
cd opinnaytetyo-rag-avustaja
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
 
Copy `.env.example` to `.env` and fill in the values:

```
api_key=<Azure OpenAI key>
base_url=<Azure OpenAI endpoint URL>
chat_model=<chat model deployment name, e.g. gpt-5-mini>
embedding_model=<embedding model deployment name, e.g. text-embedding-3-small>
```
 
## Quick start with the example data
 
The `ExampleProject/` folder contains five **fictional** sources on the topic "splitting of oven sausages", along with a ready-made `metadata.json`.
 
```powershell
python add.py .\ExampleProject demo
python ask.py demo "Miksi uunimakkara halkeaa uunissa?"
```
 
Or in the browser:
 
```powershell
streamlit run app.py
```
 
More questions to try (questions are asked in Finnish):
 
- *Kannattaako makkaraan tehdä viillot ennen paistamista?* (Should the sausage be scored before baking?)
- *Mikä on sinapin merkitys paistamisessa?* (What does mustard do during baking?)
- *Miten kiertoilmauuni eroaa tavallisesta uunista?* (How does a fan oven differ from a conventional oven?)
Example answer in Streamlit:

![Streamlit app answering a question from the example sources](docs/demo.png)
 
## Using your own sources
 
```powershell
python extract_metadata.py .\sources   # creates sources\metadata.json
# Check metadata.json by hand. Fix any errors and delete the "citation*" and
# "reference" fields of the fixed source so they are rebuilt.
python extract_metadata.py .\sources
python add.py .\sources thesis
python ask.py thesis
```
 
`add.py` supports `.pdf`, `.md` and `.txt` files. Running it again updates existing chunks instead of creating duplicates.
 
## Files
 
| File | Purpose |
|---|---|
| `ai.py` | Azure OpenAI client, embedding function and ChromaDB collections |
| `extract_metadata.py` | Structured metadata extraction and Oamk citation formatting |
| `add.py` | Reading, chunking and storing documents in the vector database |
| `ask.py` | Retrieval, answer generation and reference list on the command line |
| `app.py` | Streamlit user interface |
| `ExampleProject/` | Fictional example sources and their metadata |
 
## Limitations
 
- Metadata extraction can make mistakes, so `metadata.json` should be checked before use.
- If you change the embedding model, rebuild your collections with `add.py`. Vectors from different embedding models cannot be compared.
- `.md` and `.txt` files are treated as a single page, so their citations always show the first page of the source.
- The Oamk guide does not cover conference papers. They are formatted following the pattern for chapters in edited books.
- The assistant helps find and understand sources. Writing the text and checking citations against the original source remain the author's job.
## About the example data
 
All authors, journals, institutions, figures and findings in `ExampleProject/` are invented and should not be used as real information. Real sources are not included in this repository for copyright reasons.
 
## Author
 
Juha Jermalainen, Oulu University of Applied Sciences (Oamk)
 