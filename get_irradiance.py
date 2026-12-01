

import sys
import requests

NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"


def get_irradiance(lat: float, lon: float) -> dict:
    
    params = {
        "parameters": "ALLSKY_SFC_SW_DWN",
        "community": "RE",       # "Renewable Energy" community preset
        "longitude": lon,
        "latitude": lat,
        "format": "JSON",
    }
    resp = requests.get(NASA_POWER_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    monthly = data["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
   
    annual_avg = monthly.get("ANN")

    return {
        "latitude": lat,
        "longitude": lon,
        "annual_avg_irradiance_kwh_m2_day": annual_avg,
        "monthly_irradiance_kwh_m2_day": {
            k: v for k, v in monthly.items() if k != "ANN"
        },
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python get_irradiance.py <latitude> <longitude>")
        sys.exit(1)

    lat, lon = float(sys.argv[1]), float(sys.argv[2])
    result = get_irradiance(lat, lon)

    print(f"\nLocation: {result['latitude']}, {result['longitude']}")
    print(f"Annual average irradiance: {result['annual_avg_irradiance_kwh_m2_day']:.2f} kWh/m2/day")
    print("\nMonthly breakdown:")
    for month, val in result["monthly_irradiance_kwh_m2_day"].items():
        print(f"  {month}: {val:.2f} kWh/m2/day")

    print("\n-> Feed 'annual_avg_irradiance_kwh_m2_day' into the solar_regressor.pkl "
          "as the 'irradiance_kwh_m2_day' feature instead of asking the user to guess it.")
