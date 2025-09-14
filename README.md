Here’s a clean **README.md** you can drop next to your `app.py` and `requirements.txt`:

---

# Community Projects H3 Geospatial Explorer

This Streamlit app lets you visualize city community project data on an interactive map.
It combines **project markers** with **H3 hexagon aggregation** to explore costs, votes, and categories at different geographic scales.

---

## Features

* 📂 **Upload your data** (CSV/Excel) with project details and latitude/longitude.
* 📍 **Markers**: one per project, with a popup showing:

  * ID, name, selected status
  * cost and votes
  * categories and targets
  * coordinates
* 🔷 **H3 Hex Layer**: aggregate projects into hexagons at configurable resolution:

  * metrics: count, votes sum/average, cost sum/average
  * color scale adjusts automatically
* 🎚️ **Filters**:

  * Selected / not selected
  * Categories and targets
  * Vote and cost ranges
* 🔎 **Sidebar controls**: toggle markers, clustering, hex opacity, and resolution.
* 💾 **Export**: download the current map as an interactive HTML file.

---

## Data Schema

The uploaded CSV/Excel file must include these **required columns** (case-sensitive):

| Column              | Type     | Description                            |
| ------------------- | -------- | -------------------------------------- |
| `ID`                | string   | Unique project identifier              |
| `cost`              | numeric  | Project cost                           |
| `votes`             | numeric  | Number of votes                        |
| `name`              | string   | Project name                           |
| `selected`          | bool/str | Project selected (`True/False/Yes/No`) |
| `latitude`          | float    | Latitude in decimal degrees            |
| `longitude`         | float    | Longitude in decimal degrees           |
| `category1`         | string   | Category (optional)                    |
| `category2`         | string   | Category (optional)                    |
| `category3`         | string   | Category (optional)                    |
| `target1`–`target5` | string   | Target groups (optional)               |

> ✅ An example dataset is built into the app for quick testing.

---

## Installation

Clone or copy this repo, then install dependencies:

```bash
pip install -r requirements.txt
```

---

## Usage

Run the Streamlit app:

```bash
streamlit run app.py
```

Then:

1. Upload your project dataset (`.csv` or `.xlsx`).
2. Adjust filters, resolution, and visualization options in the sidebar.
3. Explore the interactive map.
4. Export the current map as an HTML file.

---

## H3 Resolution Guide

The **H3 resolution** slider controls hex size:

* Lower values → **bigger hexes** (regional scale).
* Higher values → **smaller hexes** (street / block scale).

| Resolution | Approx. edge length | Use case              |
| ---------- | ------------------- | --------------------- |
| 7          | \~1 km              | Neighborhood          |
| 9          | \~150 m             | City block            |
| 12         | \~10 m              | Small building / park |

> ⚠️ Higher resolutions generate more hexes → slower rendering on large datasets.

---

## Requirements

* Python 3.9+
* Streamlit
* Pandas
* Folium
* Streamlit-Folium
* H3 (v4, string API)
* OpenPyXL (for Excel input)

See [`requirements.txt`](./requirements.txt) for exact versions.

---

## Exporting

Use the **Export panel** on the right to download the current map as an HTML file.
The exported map is fully interactive and can be shared or embedded.

---

## License

MIT License. Use and adapt freely for your city or community projects.

---

Would you like me to also include a **sample CSV file** (with the schema and 3–5 dummy projects) so that anyone cloning your repo can test the app right away without setting up their own data?
