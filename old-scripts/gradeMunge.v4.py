import sys
import argparse
import pandas as pd
import numpy as np
from argparse import RawTextHelpFormatter

""" Somewhat stupid script to munge zybooks grades into a canvas importable format.
    Make a canvas uploadable csv for a graded CSE20 Assignment. 
        To do the grading: 
        1. Download a canvas gradebook including all students (Only the first five info columns will be used)
        2. Download report for an assignment from "Assignments" tab in zyooks.
        3. Go to "Reporting" tab in Zybooks and select all items for the assignment.
        4. Set "From" to the first date of class and "Until" to the late due date (e.g. two weeks later than the 
        due date) for the assignment
        5. Download a late report for the assignment
        6. Run the script
        7. Publish the assignment on canvas. 
        8. Import the "cse20_graded_<Assignment Name>_<Canvas Date And Time>.csv" to canvas

        Outputs: graded.csv and missing_students.csv'
"""


def missing_students(canvas_df, zy_class_df, assignment_name):
    # find student's missing zybook scores, emails in canvas dataframe that are not(~) in the zybooks class dataframe
    canvas_students_missing_zybook_scores = canvas_df[canvas_df["SIS Login ID"].notna() &
                                                      ~canvas_df["SIS Login ID"].isin(zy_class_df["SIS Login ID"])]
    print('\nNumber of students missing', assignment_name, 'scores:', len(canvas_students_missing_zybook_scores),
          '\n')
    # write out csv of students missing zybook scores
    canvas_students_missing_zybook_scores.to_csv("students_missing_%s.csv" % assignment_name, sep=",", encoding='utf-8',
                                                 index=False)


def main(zybooks_file, zybooks_late_file, canvas_file, weight, late_weight, assignment_name):
    # store zybooks csv as pandas dataframe and add assignment_name field
    zy_df = pd.read_csv(zybooks_file)

    # store late zybooks csv
    zy_late_df = pd.read_csv(zybooks_late_file)

    ## Just use 'Percent Grade' field for grade/100; weights will be handeled in canvas
    # zybooks has exported this column as both "Percent grade" and "Percent score"
    percent_column = zy_df.filter(regex=r"^Percent (grade|score)$").columns[0]
    zy_df[assignment_name] = zy_df[percent_column]

    # taking the denominator from this sheet because skipped sections aren't accounted for
    # in the late report for some reason...
    denom = zy_df.filter(like="Points earned (out of").columns[0]
    denom = int(denom.split(" ")[-1].split(")")[0])

    # For the late report taken from "Reports" tab

    # This is a bit hack-y since we need to remove the lab portions
    # The late report omits the "Challenge total" column when no challenge activities are selected
    late_points = pd.Series(0.0, index=zy_late_df.index)
    late_denom = 0
    for total_name in ['Participation total', 'Challenge total']:
        total = zy_late_df.filter(like=total_name)
        if total.empty:
            continue
        total_weight = int(total.columns[0].split("(")[1].split(")")[0])
        late_points += pd.to_numeric(total.iloc[:, 0], errors='coerce').fillna(0) * total_weight
        late_denom += total_weight

    if late_denom != denom:
        print(f"Warning! The denominator from the assignment report ({denom}) does not match the one from the late report ({late_denom}). Are you sure that you checked the right assignments when generating the late report?")

    zy_late_df["late_grade"] = np.minimum(late_points / denom, 100)

    # Add email field to match canvas's
    # convert to lower case to avoid case sensitive inconsistencies
    zy_df["SIS Login ID"] = zy_df["Primary email"].str.lower()
    zy_late_df["SIS Login ID"] = zy_late_df["Primary email"].str.lower()

    # store canvas csv as df
    canvas_df = pd.read_csv(canvas_file)
    # Gradebook exports may have "Manual Posting" and/or "Points Possible" rows above the students
    is_points_row = canvas_df['Student'].astype(str).str.strip() == 'Points Possible'
    has_points_row = is_points_row.any()
    canvas_df = canvas_df[canvas_df['SIS Login ID'].notna() | is_points_row].reset_index(drop=True)
    # Deal with IDs being infered as floats instead of ints
    canvas_df['ID'] = pd.to_numeric(canvas_df['ID'], errors='coerce').astype('Int64')

    # convert to lower case to avoid case sensitive inconsistencies
    canvas_df["SIS Login ID"] = canvas_df["SIS Login ID"].str.lower()

    # select only student emails from Paten's class in the zybooks file
    zy_class_df = zy_df.loc[(zy_df["SIS Login ID"].isin(canvas_df["SIS Login ID"]))]
    zy_late_class_df = zy_late_df.loc[(zy_late_df["SIS Login ID"].isin(canvas_df["SIS Login ID"]))]
    # print(zy_class_df.head(5))

    missing_students(canvas_df, zy_class_df, assignment_name)

    # add scores for assignment being graded
    graded_canvas_df = pd.merge(canvas_df, zy_class_df[['SIS Login ID', assignment_name]], how="outer",
                                on=["SIS Login ID"])
    # add grades for late submissions
    graded_canvas_late_df = pd.merge(graded_canvas_df, zy_late_class_df[['SIS Login ID', "late_grade"]], how="outer",
                                     on=["SIS Login ID"])
    graded_canvas_late_df[assignment_name] += (graded_canvas_late_df["late_grade"] - graded_canvas_late_df[
        assignment_name]) * late_weight

    # Only keep required columns
    graded_canvas_late_df = graded_canvas_late_df[
        ["Student", "ID", "SIS Login ID", "Section", assignment_name]]
    # replace empty scores with 0's
    graded_canvas_late_df[assignment_name] = graded_canvas_late_df[assignment_name].replace(np.nan, 0)

    # convert percent to points out of the zybooks total
    graded_canvas_late_df[assignment_name] = (graded_canvas_late_df[assignment_name] * denom / 100).round(2)
    if has_points_row:
        points_mask = graded_canvas_late_df["Student"].str.strip() == "Points Possible"
        graded_canvas_late_df.loc[points_mask, assignment_name] = denom
        graded_canvas_late_df = pd.concat([graded_canvas_late_df[points_mask], graded_canvas_late_df[~points_mask]])

    # Canvas matches columns by "<Assignment Name> (<assignment id>)"
    canvas_column = next((c for c in canvas_df.columns if c.startswith(assignment_name + " (")), None)
    if canvas_column:
        graded_canvas_late_df = graded_canvas_late_df.rename(columns={assignment_name: canvas_column})
    else:
        print(f"Warning! No gradebook column found for '{assignment_name}'. Canvas may create a new assignment on import.")

    # print some assignment information
    print(f'output files: cse20_graded_{assignment_name}.csv, students_missing_{assignment_name}.csv\n')
    scores = graded_canvas_late_df[canvas_column or assignment_name]
    if has_points_row:
        scores = scores[graded_canvas_late_df["Student"].str.strip() != "Points Possible"]
    print(f'average score: {round(np.mean(scores), 2)} / {denom}\n')

    # write out graded csv
    date_and_time = canvas_file.split("_")[0]
    graded_canvas_late_df.to_csv(f"cse20_graded_{assignment_name}.csv", sep=",", encoding='utf-8',
                                 index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="""
    Make a canvas uploadable csv for a graded CSE20 Assignment. 
        To do the grading: 
         \t1. Download a canvas gradebook including all students (Only the first five info columns will be used)
         \t2. Download report for an assignment from "Assignments" tab in zyooks.
         \t3. Go to "Reporting" tab in Zybooks and select all items for the assignment.
         \t4. Set "From" to the first date of class and "Until" to the late due date (e.g. two weeks later than the due date) for the assignment
         \t5. Download a late report for the assignment
         \t6. Run the script
         \t7. Publish the assignment on canvas. 
         \t8. Import the "cse20_graded_<Assignment Name>_<Canvas Date And Time>.csv" to canvas
        
        Ouputs: graded.csv and missing_students.csv""",
                                     formatter_class=RawTextHelpFormatter)

    parser.add_argument(
        "-z", metavar='--zybooks_file',
        required=True,
        type=str,
        help="zybooks file"
    )

    parser.add_argument(
        "-x", metavar='--zybooks_late_file',
        required=True,
        type=str,
        help="zybooks late file"
    )

    parser.add_argument(
        "-c", metavar='--canvas_file',
        required=True,
        type=str,
        help="canvas grade file"
    )

    parser.add_argument(
        "-w", metavar='--weight',
        required=False,
        type=float,
        help="grade weight"
    )

    parser.add_argument(
        "-l", metavar='--late_weight',
        required=False,
        default=0.8,
        type=float,
        help="late weight"
    )

    parser.add_argument(
        "-a", metavar='--asm_name',
        required=True,
        type=str,
        help="Canvas assignment name"
    )

    args = parser.parse_args()

    main(zybooks_file=args.z, zybooks_late_file=args.x, canvas_file=args.c, weight=args.w, late_weight=args.l,
         assignment_name=args.a)
