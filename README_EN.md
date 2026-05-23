# TransferRoute Solver

Transfer Patient Vehicle Routing Optimizer — uses OR-Tools constraint solver to optimize routing for medical consortium transfer patients, considering patient appointment time windows, hospital parking availability, driver schedules and other constraints, outputting dispatch schedules and mileage statistics.

## Project Background

In the medical consortium model, vehicle dispatching for transferring patients from primary healthcare institutions to central hospitals is a complex operations research problem. Traditional methods rely on manual scheduling, which is inefficient and difficult to accommodate multiple constraints. This project uses VRP (Vehicle Routing Problem) modeling and OR-Tools solver to provide an intelligent solution for transfer scheduling.

## Core Modules

- **Data Adapter Layer** (`src/data_adapter.py`): Reads transfer records, driver schedules, vehicle information, and hospital parking availability from CSV/Excel
- **VRP Solver Engine** (`src/vrp_engine.py`): Implements constraint solving using OR-Tools
- **Rich CLI Reporter** (`src/reporter.py`): Colorful console output and HTML visualization reports

## Tech Stack

- Python 3.8+
- OR-Tools (Google Constraint Solver)
- Rich (Terminal Beautification)
- Pandas (Data Processing)

## Directory Structure

```
transfer-route-solver/
├── src/
│   ├── __init__.py
│   ├── models.py          # Data model definitions
│   ├── data_adapter.py    # Data adapter layer
│   ├── vrp_engine.py      # VRP solver engine
│   ├── cli.py             # CLI entry point
│   ├── reporter.py        # Report generator
│   ├── config.py          # Configuration management
│   ├── logger.py          # Logging module
│   ├── exceptions.py      # Exception definitions
│   └── i18n.py            # Internationalization
├── data/
│   ├── sample_transfers.csv    # Transfer records sample
│   ├── sample_drivers.csv      # Driver schedules sample
│   ├── sample_vehicles.csv     # Vehicle information sample
│   ├── sample_hospitals.csv    # Hospital information sample
│   └── sample_locations.json  # Location latitude/longitude
├── tests/
│   ├── test_data_adapter.py
│   ├── test_vrp_engine.py
│   ├── test_cli.py
│   └── test_reporter.py
├── requirements.txt
├── README.md
└── buymeacoffee.png
```

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Basic Usage

```bash
# View help
python -m src.cli --help

# Run scheduling (using sample data)
python -m src.cli \
  --input data/sample_transfers.csv \
  --drivers data/sample_drivers.csv \
  --vehicles data/sample_vehicles.csv \
  --hospitals data/sample_hospitals.csv \
  --output output/routes.json

# Validate data format (without solving)
python -m src.cli --dry-run --input data/sample_transfers.csv

# Output HTML report
python -m src.cli --format html --output output/report.html \
  --input data/sample_transfers.csv \
  --drivers data/sample_drivers.csv \
  --vehicles data/sample_vehicles.csv \
  --hospitals data/sample_hospitals.csv
```

## CLI Arguments

| Argument | Description |
|------|------|
| `--input` | Transfer records CSV file path |
| `--drivers` | Driver schedules CSV file path |
| `--vehicles` | Vehicle information CSV file path |
| `--hospitals` | Hospital information CSV file path |
| `--output` | Output file path (supports JSON/CSV) |
| `--format` | Output format: `json`, `csv`, `console`, `html` |
| `--verbose` | Enable verbose logging |
| `--dry-run` | Validate data only, no solving |
| `--config` | Specify configuration file path |

## Output Format

### JSON Output

```json
{
  "routes": [
    {
      "driver_id": "D001",
      "vehicle_id": "V001",
      "route": ["P1", "P3", "P5"],
      "total_distance": 45.2,
      "total_time": 120
    }
  ],
  "metrics": {
    "total_distance": 156.8,
    "total_time": 380,
    "empty_driving_rate": 0.12
  }
}
```

### Console Output

- Route summary (total routes, total distance, total time, empty driving rate)
- Driver schedule table
- Warnings for unassigned transfer requests

## Algorithm Description

This project uses Google OR-Tools constraint solver, modeled as a VRP (Vehicle Routing Problem) variant:

1. **Distance Constraint**: Spherical distance calculation based on Haversine formula
2. **Time Window Constraint**: Must arrive within patient's appointment time window
3. **Driver Schedule Constraint**: Driver working time limits
4. **Parking Space Constraint**: Target hospital must have available parking space
5. **Vehicle Capacity Constraint**: Passenger limit per vehicle

## FAQ

**Q: What to do when no solution is found?**
A: The system outputs a partial solution and warns about unassigned transfer requests, supporting emergency mode (simplified constraints for faster solving).

**Q: How to handle large data volumes?**
A: Batch processing is recommended, or adjust solving time limit (`--config` specifies `time_limit`).

**Q: How to adjust solving strategy?**
A: Different `metaheuristic` can be specified via `--config` (GREEDY_DESCENT, GUIDED_LOCAL_SEARCH, TABU_SEARCH).

**Q: How to improve solving quality?**
A: Increase `time_limit` (default 30 seconds), or use GUIDED_LOCAL_SEARCH metaheuristic.

**Q: How does parking space constraint work?**
A: The system automatically checks based on hospital parking capacity and time window to ensure vehicles have a place to park.

## Core Algorithm Details

This project uses Google OR-Tools constraint solver, modeled as a VRP (Vehicle Routing Problem) variant:

1. **Distance Constraint**: Spherical distance calculation based on Haversine formula
2. **Time Window Constraint**: Must arrive within patient's appointment time window
3. **Driver Schedule Constraint**: Driver working time limits
4. **Parking Space Constraint**: Target hospital must have available parking space
5. **Vehicle Capacity Constraint**: Passenger limit per vehicle

See [docs/ALGORITHM.md](docs/ALGORITHM.md).

## Architecture Design

The project uses modular design with clear module responsibilities:

- **Data Adapter Layer**: Responsible for reading transfer records, driver schedules, vehicle information, and hospital information from multiple data sources
- **VRP Solver Engine**: Implements constraint solving based on OR-Tools, supporting multiple constraint conditions
- **CLI Entry Point**: Rich-based command line interface supporting multiple output formats
- **Report Generator**: Supports colorful console output and HTML visualization reports

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Dependencies

| Dependency | Version | Description |
|------|------|------|
| or-tools | >=9.0 | Google Constraint Solver |
| rich | >=13.0 | Terminal beautification |
| pandas | >=2.0 | Data processing |
| pytest | >=7.0 | Unit testing framework |