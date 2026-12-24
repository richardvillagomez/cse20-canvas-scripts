import sys
import argparse
import pandas as pd
import numpy as np
from argparse import RawTextHelpFormatter

""" Somewhat stupid script to munge ONTIME zybooks grades into a canvas importable format.

	Make a canvas uploadable csv for an graded CSE20 Assignment completed on time. 
    	To do the grading: 
    	 1. Download entire canvas gradebook 
    	 2. Download report for assignment (eg. "Reading 1 - Intro") from zyooks's. 
    	 3. Run the script
    	 4. Publish the assignment on canvas. 
    	 5. Import the "cse20_graded_<Assignment Name>_<Canvas Date And Time>.csv" to canvas
    	Note: if you publish on canvas first it will still work - but it looks like 2 assignments at first
    	
    	Usage: python3 gradeMunge.v2.py -z <zybooks_file> -c <canvas_file> -a "<asm_name>""

    	Ouputs: graded.csv and missing_students.csv'
"""
	
def missing_students(canvas_df, zy_class_df, assignment_name):
	# find student's missing zybook scores, emails in canvas dataframe that are not(~) in the zybooks class dataframe
	canvas_students_missing_zybook_scores = canvas_df[ ~canvas_df["SIS Login ID"].isin( zy_class_df["SIS Login ID"] ) ] 
	print('\nNumber of students missing', assignment_name,'scores:',len(canvas_students_missing_zybook_scores)-1, '\n')
	# write out csv of students missing zybook scores
	canvas_students_missing_zybook_scores.to_csv("students_missing_%s.csv" %assignment_name, sep=",",encoding='utf-8',index=False)

def main(zybooks_file, canvas_file, weight, assignment_name):
	
	# store zybooks csv as pandas dataframe and add assignment_name field
	zy_df = pd.read_csv(zybooks_file)

	## Just use 'Percent grade' field for grade/100; weights will be handeled in canvas
	zy_df[assignment_name] = zy_df["Percent grade"]

	# Add lowercase email field to match canvas's
	zy_df["SIS Login ID"] = zy_df["Primary email"].str.lower()
	# print('zyboks',zy_df.head(50))


	# store canvas csv as df 
	canvas_df = pd.read_csv(canvas_file)
	# Deal with IDs being infered as floats instead of ints
	canvas_df.at[0,'ID'] = 0
	canvas_df['ID'] = canvas_df['ID'].astype(int)
	canvas_df.at[0,'ID'] = pd.NA
	# convert to lower case to avoid case sensitive inconsistencies
	canvas_df["SIS Login ID"] = canvas_df["SIS Login ID"].str.lower()

	# select only student emails from Paten's class in the zybooks file 
	zy_class_df = zy_df.loc[ (zy_df["SIS Login ID"].isin(canvas_df["SIS Login ID"])) ]
	# print('canvas',zy_class_df.head(50))

	missing_students(canvas_df, zy_class_df, assignment_name)

	# add scores for assignment being graded
	graded_canvas_df = pd.merge(canvas_df, zy_class_df[['SIS Login ID',assignment_name]], how="outer", on=["SIS Login ID"])
	# add row: points possible =  100
	graded_canvas_df.at[0,assignment_name] = 100
	# replace empty scores with 0's
	graded_canvas_df[assignment_name] = graded_canvas_df[assignment_name].replace(np.nan,0)
	# only keep required columns
	graded_canvas_df = graded_canvas_df[["Student","ID","SIS User ID","SIS Login ID","Section", assignment_name]]
	# print some assignment information
	print(f'output files: cse20_graded_{assignment_name}.csv, students_missing_{assignment_name}.csv\n')
	print('average score:',round(np.mean(graded_canvas_df[assignment_name]),2),'\n')

	# write out graded csv
	date_and_time = canvas_file.split("_")[0]
	graded_canvas_df.to_csv(f"cse20_graded_{assignment_name}_{date_and_time}.csv", sep=",",encoding='utf-8',index=False)


'''3. Run the script
4. Publish the assignment on canvas. 
5. Import the "cse20_graded_<Assignment Name>_<Canvas Date And Time>.csv" to canvas
Note: if you publish on canvas first it will still work - but it looks like 2 assignments at first

Usage: python3 gradeMunge.v2.py -z <zybooks_file> -c <canvas_file> -a "<asm_name>""

Ouputs: graded.csv and missing_students.csv'
'''

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='''
    	Makes a canvas uploadable csv for a graded CSE20 Assignment.
    	To do the grading: 
    	\t 1. Download entire canvas gradebook 
    	\t 2. Download report for assignment (eg. "Reading 1 - Intro") from zyooks's. 
    	\t 3. Publish the assignment on canvas. 
    	\t 4. Run the script.
    	\t 5. Import the the "cse20_graded_<Assignment Name>_<Canvas Date And Time>.csv" to canvas 
    	
    	Usage: python3 gradeMunge.v2.py -z <zybooks_file> -c <canvas_file> -a "<asm_name>""

    	Ouputs: graded.csv and missing_students.csv''',
    	formatter_class=RawTextHelpFormatter)

    parser.add_argument(
    "-z", metavar='--zybooks_file',
    required=True,
    type=str,
    help="zybooks file"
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
    "-a", metavar='--asm_name',
    required=True,
    type=str,
    help="Canvas assignment name (eg: 'Assignment 1') "
    )

    args = parser.parse_args()

    main(zybooks_file=args.z, canvas_file=args.c, weight=args.w, assignment_name=args.a)

