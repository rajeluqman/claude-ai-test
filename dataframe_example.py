import pandas as pd

data = {
    "Name": ["Alice", "Bob", "Charlie", "Diana", "Eve"],
    "Age": [25, 30, 35, 28, 22],
    "Score": [88.5, 92.0, 75.3, 85.7, 91.2],
}

df = pd.DataFrame(data)
print(df)
