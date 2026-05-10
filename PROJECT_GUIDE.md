# CS-245 FD004 Project — Quick Guide

This folder contains the full project. Open the `cmapss_fd004/` directory.

## Key files
- `cmapss_fd004/README.md` — full project README
- `cmapss_fd004/notebooks/cmapss_fd004_end_to_end.ipynb` — Jupyter notebook
- `cmapss_fd004/report/CS245_FD004_Project_Report.docx` — written report
- `cmapss_fd004/slides/CS245_FD004_Project_Presentation.pptx` — slide deck
- `cmapss_fd004/app/streamlit_app.py` — Streamlit demo
- `cmapss_fd004/src/` — modular Python source
- `cmapss_fd004/requirements.txt` — dependencies

## Run order
```bash
cd cmapss_fd004
pip install -r requirements.txt
# Drop train_FD004.txt, test_FD004.txt, RUL_FD004.txt into data/
python -m src.train_all
jupyter notebook notebooks/cmapss_fd004_end_to_end.ipynb
streamlit run app/streamlit_app.py
```

## Data
Download FD004 from https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data
and place the three FD004 .txt files in `cmapss_fd004/data/`.
