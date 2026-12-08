# Help-Centre FAQ Assistant

A deterministic help-centre assistant for the fictional Aurora Store. It answers questions only from bundled help articles with citations, offers and creates validated support tickets after explicit confirmation, looks up tickets, and logs conversation transcripts. The project uses synthetic data only.

```bash
cd help-centre-faq-assistant
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
streamlit run app.py   # web chat
python app.py          # console chat
pytest -q
```

See `help-centre-faq-assistant/README.md` for full setup, configuration, tests, transcripts, module ownership, lab notes, and limitations.
