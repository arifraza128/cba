# SmartText AI — Basic Generative AI Project

A simple AI text summarizer built with Python, Streamlit, and the Hugging Face
`google/flan-t5-small` model. It runs locally after the model is downloaded and
does not require an OpenAI API key.

## Requirements
- Python 3.10 or newer (Python 3.11 recommended)
- Internet connection for the first model download
- Several hundred MB of storage for model files

## Windows setup (PowerShell)

1. Extract this ZIP file.
2. Open PowerShell in the extracted `SmartTextAI` folder.
3. Create and activate a virtual environment:

   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Start the app:

   ```powershell
   streamlit run app.py
   ```

6. Open the local address shown in the terminal (usually http://localhost:8501).

The first run downloads the model. Later runs can use the downloaded model locally.
