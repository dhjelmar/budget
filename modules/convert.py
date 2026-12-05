import pandas as pd
import numpy as np
from datetime import datetime as dt
import warnings

def convert(file,
            sheet='Sheet1',
            year=2027,
            col_acct_budget_keep=[0,2,5],
            col_rename=['Year', 'Account_budget', 'Budget', 'AccountNum']):
    '''
    CONVERT OFFICE VERSION OF BUDGET DATA TO PANDAS DATAFRAME
    input:  file = xlsx file in format used by office for developing budget
            col_account_budget_keep = list of columns with:
                - account number and name
                - budget dollar amount
                - keep is a column that identifies which rows to keep by having the cell not blank
            col_rename = List of 4 names for column headings in order needed
                         Values represent year, account # and description, dollars, and account number
    output: dataframe with col_rename columns
    '''

    warnings.filterwarnings(
        "ignore",
        message="Conditional Formatting extension is not supported",
        category=UserWarning,
    )

    ## read budget file, select specified columns by number
    df = pd.read_excel(file, sheet_name=sheet)
    budget_header = df.columns[col_acct_budget_keep[1]]
    df = df.iloc[:, col_acct_budget_keep].copy()

    ## add temporary new neames for remaining columns then add year
    df.columns = ['account', 'budget', 'keep']
    df['year'] = year

    ## remove any row where keep column is NaN then drop that column
    ## this is important to strip out non-budget rows
    df = df.dropna(subset = ['keep']).copy()
    df = df.drop(columns=['keep'])

    ## create another column with budget line item number only because database not consistent with descriptions
    df['accountnum'] = df.account.str.extract(r'(^\d+a|^\d+)')

    ## reorder
    df = df[['year', 'account', 'budget', 'accountnum']]

    ## create column indicating whether account is income (In) or expense (Out)
    df['accountnum'] = df['accountnum'].apply(int) # convert back to string for merge later
    df['InOrOut'] = np.where(df['accountnum'] < 5000, 'In', 'Out')
    df['accountnum'] = df['accountnum'].apply(str) # convert back to string for merge later
    df['budget'] = np.where(df['InOrOut'] == 'In', df.budget, -df.budget)
    df = df.drop(columns=['InOrOut'])

    df.columns = col_rename

    return df