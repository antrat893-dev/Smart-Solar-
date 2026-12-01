# Smart Solar

A web app that suggests a rooftop solar setup for a home. You enter your location, monthly electricity use, usable roof area and budget, and it tells you what size system fits, which panel type to pick, roughly what it will cost after subsidy and how long it takes to pay back.

Built as a college project with Flask, MySQL, plain HTML/JS, scikit-learn and TensorFlow.

## What it does

- Takes location, monthly consumption (kWh), roof area (m2) and budget (Rs)
- Looks up the location with OpenStreetMap Nominatim and the yearly sunlight for it from NASA POWER
- Uses two scikit-learn models: a regressor (capacity, output, ROI) and a classifier (panel type)
- Checks the roof photo with a MobileNetV2 model that sorts it into full sun, partial shade or heavy shade (and rejects photos that are not a roof)
- Sizes the final system with a planner that respects roof area and budget limits
- Works out cost, PM Surya Ghar subsidy, yearly savings and payback
- Makes a PDF report for every recommendation
- Login with three roles (customer, vendor, admin), installation bookings and status tracking
- Forgot password with a 6-digit email OTP

## Shading across the day

One photo only shows the roof at one time of day, and a roof that is sunny at 9 am can be mostly shaded by 4 pm. So the app takes photos for three slots:

| Slot | Time | Weight |
|---|---|---|
| Morning | 8-11 | 0.30 |
| Midday | 12-2 | 0.45 |
| Afternoon | 2-5 | 0.25 |

Each photo is classified and turned into a factor: full sun 1.0, partial shade 0.6, heavy shade 0.25. The final shade factor is the weighted sum, and it scales the yearly energy estimate. A slot with no photo is treated as partial shade. At least one photo is required, and the result shows a confidence level (1 photo low, 2 medium, 3 high).

Example: morning full sun, midday partial, afternoon heavy gives 0.30 x 1.0 + 0.45 x 0.6 + 0.25 x 0.25 = 0.63.

## Project layout

```
backend/backend/
    run.py                 starts the Flask app
    config.py              settings
    seed_data.py           demo users and catalog data
    app/ml/                planner, photo check, subsidy, model loading, NASA/geocoding calls
    app/models/            database models
    app/routes/            auth, recommend, booking, report endpoints
frontend/frontend/         HTML pages, css and js
train_models.py            trains the regressor and classifier
train_shading_classifier.py   trains the shading CNN
solar_dataset.csv          training data for the sklearn models
```

## Running it locally

You need Python 3.12 and a MySQL server.

```
python -m venv venv312
venv312\Scripts\activate
pip install flask flask-sqlalchemy flask-jwt-extended pymysql requests pillow numpy pandas scikit-learn joblib reportlab tensorflow
```

Create a MySQL database called `solar_app` and put your own username and password in the database URL in `backend/backend/config.py`. Set `SECRET_KEY` and `JWT_SECRET_KEY` as environment variables (there are development defaults, but do not use those anywhere real).

For the OTP emails, set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER` and `SMTP_PASSWORD` as environment variables. If `SMTP_HOST` is not set, the OTP is printed in the console instead, which is handy for testing.

Create the demo users once, then start the server:

```
cd backend\backend
python seed_data.py
python run.py
```

Open the pages in `frontend/frontend`, starting with `index.html`.

The demo accounts made by `seed_data.py` use a throwaway password, `demo1234`. It is only for local testing.

## Models

`solar_panel_classifier.pkl` and `shading_classifier.h5` are in the repo. `solar_regressor.pkl` is not, because it is over GitHub's 100 MB file limit, so the recommendation endpoint will not work until that file is placed in `backend/backend`. It can be trained again with `train_models.py` using `solar_dataset.csv`. The roof photo dataset is also not included.

## Rules the planner follows

- The smallest system it will plan is 1 kW, so the minimum budget is Rs 45,000 (Thin-Film) and the minimum roof is 5.5 m2 (Monocrystalline)
- Roughly Rs 65,000 / 55,000 / 45,000 per kW for Mono / Poly / Thin-Film, which is an assumption and varies a lot in reality
- Grid tariff is assumed to be Rs 7 per kWh
- Subsidy follows the PM Surya Ghar slabs (Rs 30,000 per kW for the first 2 kW, Rs 18,000 for the next kW, capped at Rs 78,000)

All cost numbers are estimates, not a quote.

## Future work

- Use the sun path (latitude, longitude, date, time) together with obstruction detection, so a single photo can be enough to estimate shade through the day. The current shading model only classifies the whole photo, it does not locate trees or buildings, so this needs an object detection or segmentation model and a bigger dataset.
- A larger and cleaner roof photo dataset for the shading model
