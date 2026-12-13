
import pandas as pd
import re

# Chemin vers le dataset
CSV_PATH = "../data/tickets_clean_avec_text_column.csv"

df = pd.read_csv(CSV_PATH)

# Expressions liées aux problèmes de mot de passe
keywords = [
    r"forgot.{0,20}password",
    r"password.{0,20}forgot",
    r"password.{0,20}reset",
    r"reset.{0,20}password",
    r"password.{0,20}recover",
    r"recover.{0,20}password",
    r"password.{0,20}recovery",
    r"password.{0,20}change",
    r"change.{0,20}password",
    r"unable to login",
    r"unable to log in",
    r"cannot login",
    r"cannot log in",
    r"account locked",
    r"locked account",
    r"invalid password",
    r"incorrect password",
    r"password expired",
    r"password authentication"
]

# Colonnes disponibles
columns = [
    col for col in ["title", "description", "solution", "text_for_embedding"]
    if col in df.columns
]

text = df[columns].fillna("").astype(str).agg(" ".join, axis=1)

# Recherche insensible à la casse
pattern = "|".join(f"(?:{keyword})" for keyword in keywords)

mask = text.str.contains(
    pattern,
    case=False,
    regex=True,
    na=False
)

results = df[mask]

print(f"Nombre total de tickets : {len(df)}")
print(f"Nombre de tickets trouvés : {len(results)}")

for _, row in results.iterrows():
    print("\n" + "=" * 70)
    print("Ticket ID :", row.get("ticket_id", "N/A"))
    print("Title :", row.get("title", "N/A"))
    print("Description :", row.get("description", "N/A"))
    print("Solution :", row.get("solution", "N/A"))
