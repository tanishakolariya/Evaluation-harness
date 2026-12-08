import pandas as pd

df = pd.read_excel("data/test_cases.xlsx")

print("Total test cases:", len(df))
print("Columns:", list(df.columns))
print("\nNew test cases:")
print(df.tail(10).to_string(index=False))