def preprocess_faq(df):
    df = df.dropna(subset=["question", "answer"]).copy()

    df["question"] = df["question"].astype(str).str.strip()
    df["answer"] = df["answer"].astype(str).str.strip()

    df = df[(df["question"] != "") & (df["answer"] != "")]#keeps only the rows where ques and ans are not empty
    df = df.drop_duplicates(subset=["question"])

    return df.reset_index(drop=True)#re-numbers the rows cleanly 0, 1, 2..