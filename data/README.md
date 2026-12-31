# The numbers behind the range

[range_check.py](../range_check.py) starts from these two tables. QuTech, the lab that runs the machines, publishes all of these numbers, and reading them needs no login. They were read on 31 December 2026 and rounded to 4 digits.

| File | What it holds |
|---|---|
| `tuna-9.csv` | What [Tuna-9's public dashboard](https://monitoring.qutech.support/public-dashboards/9442d29aaa594366a15c97e36da35bab) showed from 17 to 31 December 2026, every 15 minutes, in UTC. There is one column for each number and qubit or pair of qubits, named as in [noise.py](../noise.py). Times are in microseconds and errors in percent. A cell is empty where the dashboard gave no value |
| `tuna-17.csv` | Two numbers for each of the 24 connected pairs of qubits on Tuna-17, both in percent. `cz_error` is the error of the two-qubit gate, from [a file by the lab](https://github.com/DiCarloLab-Delft/QuantumInspireUtilities/blob/f7597ab08af59184d20c4952b73a0232a77a6e7f/qi_utilities/device_simulation/backend_parameters.json) (MIT license, Copyright (c) 2023 DiCarlo Lab). The other columns are the median Bell-state error on [its public dashboard](https://monitoring.qutech.support/public-dashboards/98cba4a674c549a2942a0108b2254e9f) in four periods of November 2026 |

To get newer numbers, ask the dashboard the way `read_dashboard` in [noise.py](../noise.py) does. `tuna-9.csv` came from the same request, but for 14 days and with one value every 15 minutes.

The MIT license of this project covers its code, not these numbers.
