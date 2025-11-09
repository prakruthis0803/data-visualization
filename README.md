# 🚨 Crime Data Visualization & Analysis Platform

A comprehensive **Streamlit-based web application** for analyzing and visualizing crime data with automatic dataset detection, multiple chart types, and interactive mapping capabilities.

![Python](https://img.shields.io/badge/Python-3.8+-blue?style=flat-square&logo=python)
![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red?style=flat-square&logo=streamlit)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

## ✨ Features

### 🤖 **Universal Dataset Support**
- **Auto-detects dataset types**: Aggregated statistics vs individual incident records
- **Smart column detection**: Automatically identifies dates, locations, crime types, coordinates
- **Flexible analysis**: Works with any CSV structure - no format requirements!

### 📊 **Multiple Visualization Types**

#### For Aggregated Data:
- 📊 **Bar Charts** - Crime distribution and state rankings
- 📈 **Line Charts** - Trends over time
- 📊 **Area Charts** - Crime composition analysis  
- 🥧 **Pie Charts** - Type distribution
- 🔥 **Heatmaps** - Intensity across categories
- 📋 **Enhanced Tables** - Color-coded data tables

#### For Individual Incident Data:
- 🗺️ **Interactive Maps** - Crime hotspots with folium
- 📈 **Time Analysis** - Daily, monthly, yearly patterns
- 📅 **Day-of-Week Analysis** - Crime patterns by weekday
- 📍 **Location Hotspots** - Geographic crime clustering
- 📊 **Statistical Summaries** - Comprehensive metrics

### 🎛️ **Smart Features**
- **Column mapping interface** for any dataset structure
- **Date/time parsing** with multiple format support
- **Geocoding support** for missing coordinates
- **Interactive filtering** by location, time, crime type
- **Professional styling** with color-coded visualizations

## 🚀 Quick Start

### Prerequisites
- Python 3.8 or higher
- Git (for cloning)

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/prakruthis0803/data-visualization.git
cd data-visualization
```

2. **Create virtual environment**
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux  
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Run the application**
```bash
streamlit run streamlit_app.py
```

5. **Open in browser**: Navigate to `http://localhost:8501`

## 📖 How to Use

### 1. **Upload Your Data**
- Click "Browse files" to upload any CSV file
- Or use the included sample dataset: `data/raw/CrimesOnWomenData.csv`

### 2. **Automatic Analysis**
The app automatically:
- Detects your dataset type (aggregated stats vs individual incidents)
- Identifies key columns (crime types, dates, locations)
- Shows appropriate analysis options

### 3. **Explore Visualizations**
- **For aggregated data**: Filter by state, year, crime type
- **For incident data**: Map columns, set date ranges, explore hotspots
- **For unknown data**: Choose custom analysis options

### 4. **Interactive Features**
- Use sidebar filters to refine your analysis
- Click on charts for detailed insights
- Export visualizations and data

## 📁 Project Structure

```
data-visualization/
│
├── streamlit_app.py          # Main Streamlit application
├── requirements.txt          # Python dependencies
├── README.md                # Project documentation
├── .gitignore               # Git ignore rules
│
├── src/                     # Source code modules
│   ├── __init__.py
│   ├── utils.py             # Data processing utilities
│   └── hotspots.py          # KDE analysis functions
│
├── data/                    # Data directory
│   ├── raw/                 # Raw datasets
│   │   └── CrimesOnWomenData.csv
│   └── processed/           # Processed/geocoded data
│
└── outputs/                 # Generated outputs
    ├── figures/             # Saved visualizations
    └── maps/                # Exported maps
```

## 🛠️ Technical Details

### Built With
- **[Streamlit](https://streamlit.io/)** - Web application framework
- **[Pandas](https://pandas.pydata.org/)** - Data manipulation
- **[Matplotlib/Seaborn](https://matplotlib.org/)** - Static visualizations
- **[Folium](https://folium.readthedocs.io/)** - Interactive maps
- **[Scikit-learn](https://scikit-learn.org/)** - KDE analysis & clustering
- **[GeoPy](https://geopy.readthedocs.io/)** - Geocoding support

### Key Components
- **Dataset Detection**: Smart algorithm recognizes data patterns
- **Column Mapping**: Flexible interface for any CSV structure  
- **Visualization Engine**: Multiple chart types with automatic selection
- **Geographic Analysis**: Coordinate-based city assignment and mapping
- **Time Series Analysis**: Trend detection and pattern recognition

## 📊 Supported Data Formats

### Aggregated Crime Statistics
```csv
State,Year,Rape,K&A,DD,AoW,DV,WT
BIHAR,2001,888,518,859,562,21,1558
GUJARAT,2001,286,857,67,756,111,3667
```

### Individual Incident Records
```csv
Report Number,Date Occurred,Crime Code,Location,Latitude,Longitude
12345,01/15/2023,BURGLARY,Main St,40.7128,-74.0060
67890,01/16/2023,ROBBERY,Oak Ave,40.7580,-73.9855
```

## 🎯 Use Cases

- **Law Enforcement**: Crime pattern analysis and resource allocation
- **Researchers**: Academic studies on crime trends and correlations
- **Policy Makers**: Data-driven decision making for public safety
- **Journalists**: Investigative reporting with visual evidence
- **Students**: Learning data analysis and visualization techniques

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Crime data analysis methodologies from criminology research
- Streamlit community for excellent documentation and examples
- Open source contributors of all the amazing libraries used

## 📞 Support

If you encounter any issues or have questions:
- Open an [issue](https://github.com/prakruthis0803/data-visualization/issues)
- Check the [documentation](https://github.com/prakruthis0803/data-visualization#readme)

---

⭐ **Star this repository** if you find it helpful!

**Built with ❤️ using Python and Streamlit**
