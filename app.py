from flask import Flask, render_template, request, redirect, url_for, flash
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')   # non-GUI backend for server
import matplotlib.pyplot as plt
import io, base64

app = Flask(__name__)
app.secret_key = "dev"  # change for production

def grade_letter(avg):
    if avg >= 90:
        return "A"
    elif avg >= 80:
        return "B"
    elif avg >= 70:
        return "C"
    elif avg >= 60:
        return "D"
    else:
        return "F"

@app.route("/")
def index():
    return render_template("upload.html")

@app.route("/analyze", methods=["POST"])
def analyze():
    if "file" not in request.files:
        flash("No file uploaded.")
        return redirect(url_for("index"))
    file = request.files["file"]
    if file.filename == "":
        flash("No file selected.")
        return redirect(url_for("index"))

    try:
        df = pd.read_csv(file)
    except Exception as e:
        flash("Could not read CSV: " + str(e))
        return redirect(url_for("index"))

    # Try to find a name column (optional)
    name_col = None
    for cand in ["Name", "Student", "StudentName", "FullName"]:
        if cand in df.columns:
            name_col = cand
            break
    if name_col is None:
        # if first column is non-numeric, use it as name
        if not np.issubdtype(df.iloc[:, 0].dtype, np.number):
            name_col = df.columns[0]

    # numeric subject columns detection (exclude common id columns)
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    for c in ["StudentID", "ID", "Roll", "RollNo", "Roll_No"]:
        if c in numeric_cols:
            numeric_cols.remove(c)

    if len(numeric_cols) == 0:
        flash("No numeric subject columns detected. Make sure CSV has columns like Math, Physics, ...")
        return redirect(url_for("index"))

    subjects = numeric_cols

    # compute average and grade
    df["Average"] = df[subjects].mean(axis=1)
    df["Grade"] = df["Average"].apply(grade_letter)

    # round numeric values for display
    df[subjects] = df[subjects].round(2)
    df["Average"] = df["Average"].round(2)

    # aggregated metrics
    avg_subjects = df[subjects].mean().round(2).to_dict()
    grade_counts = df["Grade"].value_counts().reindex(["A","B","C","D","F"], fill_value=0).to_dict()
    top_performers = df.sort_values("Average", ascending=False).head(5)

    # ---- Create Average per Subject bar chart (base64) ----
    fig, ax = plt.subplots(figsize=(8,4))
    ax.bar(list(avg_subjects.keys()), list(avg_subjects.values()))
    ax.set_ylabel("Average Marks")
    ax.set_title("Average per Subject")
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    avg_plot = base64.b64encode(buf.getvalue()).decode("ascii")

    # ---- Grade distribution pie chart ----
    labels = [k for k,v in grade_counts.items() if v > 0]
    sizes = [v for v in grade_counts.values() if v > 0]
    fig2, ax2 = plt.subplots(figsize=(6,6))
    if sum(sizes) == 0:
        ax2.text(0.5, 0.5, "No grades", ha="center")
    else:
        ax2.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=90)
        ax2.axis("equal")
    ax2.set_title("Grade Distribution")
    buf2 = io.BytesIO()
    fig2.savefig(buf2, format="png")
    plt.close(fig2)
    buf2.seek(0)
    grade_plot = base64.b64encode(buf2.getvalue()).decode("ascii")

    # prepare data for template
    if name_col:
        top_list = top_performers[[name_col] + subjects + ["Average", "Grade"]].to_dict(orient="records")
    else:
        top_list = top_performers[subjects + ["Average", "Grade"]].to_dict(orient="records")

    preview = df.head(10).to_dict(orient="records")

    return render_template(
        "results.html",
        avg_subjects=avg_subjects,
        grade_counts=grade_counts,
        avg_plot=avg_plot,
        grade_plot=grade_plot,
        top_list=top_list,
        subjects=subjects,
        preview=preview,
        name_col=name_col
    )

if __name__ == "__main__":
    app.run(debug=True)
