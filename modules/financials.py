#%%
import pandas as pd
import numpy as np
import datetime as dt
import jellyfish
import modules as my

class financials():
    '''
    
    '''
    def __init__(self, year, actual, budget, map):
        self.year = year

        # restrict actual to requested year
        self.actual = actual.loc[actual.Year == year].copy()

        # restrict budget to requested year
        self.budget = budget.loc[budget.Year == year].copy()

        # map
        self.map = map

        # add missing budget entries at time 0
        self.actual = self.add_missing()

        # summarize at InOrOut
        self.InOrOut = self.pivot(levels=['InOrOut'])

        # summarize at L1
        self.L1 = self.pivot(levels=['InOrOut', 'L1'])

        # summarize at L2
        self.L2 = self.pivot(levels=['InOrOut', 'L1', 'L2'])

        # summarize at Account level
        self.Account = self.pivot(levels=['InOrOut', 'L1', 'L2', 'Account'])

    def ytd(self):
        '''
        
        '''

                
    def pivot(self, levels):
        # if len(levels)==2:
        #     breakpoint()
        #     print(self.actual.loc[self.actual.L1=='NoMap',['Date','Amount','L1']].head())
        actual_sum = self.actual.pivot_table(index=levels, 
                                values=['Amount'], 
                                aggfunc='sum').reset_index()
        if 'Date' in levels: 
            record = actual_sum
        else:
            budget_sum = self.budget.pivot_table(index=levels, 
                                            values=['Budget'], 
                                            aggfunc='sum').reset_index()
            record = pd.merge(actual_sum, budget_sum, how='outer', on=levels)

        if ('Amount' in record.columns) & ('Budget' in record.columns):
            record['YTD%'] = round(record.Amount / record.Budget * 100, 0)

        return record
    
    def multilevel(self, df, levels=['InOrOut', 'L1']):
        # return dataframe with multilevel index
        # can flatten again with df.reset_index()
        return df.set_index(levels)

    def history(self, level):
        if level == 'L1':
            df = self.pivot(levels=['Date', 'L1', 'InOrOut'])
        elif level == 'L2':
            df = self.pivot(levels=['Date', 'L2', 'L1', 'InOrOut'])
        elif level == 'Account':
            df = self.pivot(levels=['Date', 'Account', 'L2', 'L1', 'InOrOut'])
        else:
            df = 'invalid level provided to function'
        return df

    def add_missing(self):
        # extract budget items
        time0 = self.budget[['Account', 'Account_budget', 'Budget', 'AccountNum']].copy()
        time0.columns     = ['Account', 'Account_Icon'  , 'Amount', 'AccountNum']
        time0.Amount = 0

        # add to actual
        time0['Date'] = dt.date(self.year, 1, 1)
        time0 = time0[[  'Date', 'Account', 'Account_Icon', 'Amount', 'AccountNum']]
        actual = self.actual[['Date', 'Account', 'Account_Icon', 'Amount', 'AccountNum']].copy()

        # following threw a future warning
        #   actual = pd.concat([time0, actual], axis=0)  # rbind; this changed type from Timestamp to datetime.date
        # fixed with the following
        frames = [df for df in [time0, actual] if not df.empty and not df.isna().all().all()]
        actual = pd.concat(frames, axis=0, ignore_index=True) if frames else actual.iloc[0:0].copy()

        # Keep date column consistent (choose one standard representation)
        if "date_col" in actual.columns:
            actual["date_col"] = pd.to_datetime(actual["date_col"])

        actual.index = range(len(actual))                 # renumber dataframe

        # concat messed up date format so following fixes it back to datetime.date
        actual['Date'] = pd.to_datetime(actual['Date']).dt.date

        actual = my.mapit(actual, self.map)

        return actual

    def similarity(self):
        similar = []
        for row in range(len(self.actual)):
            a = jellyfish.jaro_similarity(str(self.actual.loc[row,'Account_Icon']),
                                          str(self.actual.loc[row,'Account']))
            similar.append(a)
        comparison = self.actual.copy()
        comparison['Similarity'] = similar
        comparison = comparison.rename(columns={'Account':'Account_map'})
        return comparison