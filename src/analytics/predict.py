# %%

import pandas as pd
import sqlalchemy

con = sqlalchemy.create_engine("sqlite:///../../data/analytics/database.db")

model = pd.read_pickle("model_fiel.pkl")
# %%

data = pd.read_sql("select * from abt_fiel", con)
data.head()

# %%

predict = model['model'].predict_proba(data[model['features']])
predict
# %%

data["predict"] = predict[:, 1]
data.head()
# %%
