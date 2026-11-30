# JSK Apartment Price Explorer (Streamlit)

MSBA 310 term project: John Naassan, Joy Khalil, Anthony Chamoun.

## Run it
1. Install Python 3.10 or later.
2. Open a terminal in this folder.
3. Run `pip install -r requirements.txt`
4. Run `streamlit run app.py`. The app opens at http://localhost:8501

An internet connection is needed for the satellite imagery (Esri World Imagery, no key required).

## What's inside
- **Satellite map:** every listing on real satellite imagery, coloured by asking price versus the model. A second view shows a heat map of price per m².
- **3D price columns:** one column per town on the satellite basemap. Height is the average price per m².
- **Price estimator:** MODEL 6 prediction with a 95% prediction interval and comparable listings.
- **Listings:** sortable table with a CSV download.
- **Model:** validation comparison and feature effects with 95% CIs.

`jsk_apartments.csv` holds the 2,173 cleaned listings from the R analysis, including the 70/30 split (`set.seed(100)`).
The app refits MODEL 6 on the same training set, so its coefficients match the R output exactly.
