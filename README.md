ARTI 503 – PROJECT STAGE 3  
Parallel Data Analysis for Large Datasets · Group 6

## FILES

- **analysis.py** runs the sequential and parallel analyses and merges worker results.
- **benchmark.py** measures execution time, speedup and efficiency.
- **reference_results.json** contains the expected results for correctness checks.
- **requirements.txt** lists the required Python packages.

## HOW EACH GROUP MEMBER RUNS THE SAME TEST

1. Install Python 3.13 and open the Stage3 folder in VS Code.
2. Create a folder named `data`. Copy `train_analysis.csv` from Assignment 2 (`Source/Data`) into it.
3. Open **Terminal → New Terminal** and install the packages once.

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Run the benchmark.

   ```bash
   python benchmark.py
   ```

5. After `PASS` appears, send the new `full_*.zip` from `results/` to the group leader.

## TEST SETTINGS

- Input sizes: 10,000 / 100,000 / 500,000 / 1,000,000 rows.
- Sequential Pandas and fresh or reused pools of 1, 2, 4 and 8 processes where available.
- Five timed runs per setting. CSV loading and one warm-up are excluded.
- Use the same code and unmodified CSV on both CPU architectures.
