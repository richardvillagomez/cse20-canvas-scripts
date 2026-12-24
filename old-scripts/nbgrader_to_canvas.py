from typing import Optional

from fire import Fire
import pandas as pd

required_columns = ['Student', 'ID', 'SIS Login ID', 'Section']


def load_gradebook(file: str, assignment_name: str):
    return pd.read_csv(
        file, 
        usecols=lambda col: col in required_columns or col.startswith(assignment_name), 
        dtype={'ID': 'Int64'}
    )


def load_grades(file: str):
    return (
        pd.read_csv(file, usecols=['Email', 'Grade'])
        .rename(columns={'Email': 'SIS Login ID'})
        .sort_values(['SIS Login ID', 'Grade'], ascending=[True, False])
        .drop_duplicates(subset='SIS Login ID', keep='first')
    )


def convert(
        out_file: str, 
        assignment_name: str, 
        gradebook_file: str, 
        grades_file: str, 
        total_points: int,
        late_grades_file: Optional[str] = None
    ):
    """
    Convert an nbgrader grades csv to a canvas grades csv.
    Args:
        out_file (str): The path to the output CSV file that will be created.
        assignment_name (str): The name of the canvas assignment. It should already be created in canvas.
        gradebook_file (str): The path to the gradebook CSV file from canvas. Should be under grades->export.
        grades_file (str): The path to the CSV file containing the grades from notebook grader at the homework deadline.
        late_grades_file (Optional[str]): The path to the CSV file the grades from notebook grader at the late deadline.
        verbose (Optional[bool]): If True, prints out invalid grades/students information. Defaults to True.
    """
    gradebook = load_gradebook(gradebook_file, assignment_name)
    # the name of the assignment in the gradebook has the id appended to the end, get the full name here
    assignment_col_name = gradebook.filter(like=assignment_name).columns[0]
    # the first row of the gradebook contains the possible points for the assignment
    possible_points = gradebook.iloc[0][assignment_col_name].item()
    # keep track of order to make sure first row is at the top
    gradebook['order'] = gradebook.index
    # the 'SIS Login ID' for the gradebook is the student's emails
    grades = load_grades(grades_file)
    gradebook = gradebook.merge(grades, on='SIS Login ID', how='left')
    gradebook['Grade'] = gradebook['Grade'].fillna(0)

    if late_grades_file != None:
        late_grades = load_grades(late_grades_file).rename(columns={'Grade': 'Late Grade'})
        gradebook = gradebook.merge(late_grades, on='SIS Login ID', how='left')
        gradebook['Late Grade'] = gradebook['Late Grade'].fillna(0)
        gradebook['Grade'] = gradebook['Grade'] + 0.8 * (gradebook['Late Grade'] - gradebook['Grade'])

    # make sure the first row is at the top
    gradebook = gradebook.sort_values('order').drop('order', axis=1)
    gradebook[assignment_col_name] = (gradebook['Grade'] / total_points) * possible_points
    out_df = gradebook[required_columns + [assignment_col_name]]
    out_df.to_csv(out_file, index=False)


if __name__ == '__main__':
    Fire(convert)
