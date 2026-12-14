## Load sites.txt from both the EnviroStor and GeoTracker folders, with the same columns for both.
import os
import config as cg
import pandas as pd


def load_sites(source_folder):
    path = os.path.join(cg.SITES_FOLDER, source_folder, cg.sites_file)
    if not os.path.exists(path):
        found = sorted(p.name for p in cg.INPUTS.glob("*_sites"))
        raise FileNotFoundError(f"Sites file not found: {path}. Check SITES_DATE in config.py. "
                                f"Site folders in {cg.INPUTS}: {found}")

    try:
        df = pd.read_csv(path, sep='\t', header=0, encoding='utf-8-sig')
    except UnicodeDecodeError:
        df = pd.read_csv(path, sep='\t', header=0, encoding='cp1252', encoding_errors='ignore')

    return df

def add_address(df):
    df['ADDRESS'] = df['STREET_NUMBER'].fillna('') + ' ' + df['STREET_NAME'].fillna('')
    return df

def mark_land_use_restrictions(df):
    """Add " - Land Use Restrictions" to the status of closed sites that have one on record and not released.

    GeoTracker's website shows this in the status, but the download keeps it in regulatory_activities.txt.
    """
    path = os.path.join(cg.SITES_FOLDER, cg.Geotracker_folder, "regulatory_activities.txt")
    records = pd.read_csv(path, sep='\t', dtype=str, encoding='latin1', quoting=3, on_bad_lines='skip')
    action = records['ACTION'].fillna('')
    restricted = records.loc[action.str.startswith('Deed Restriction / Land Use Restriction'), 'GLOBAL_ID']
    released = records.loc[action.str.startswith('Deed Restriction Release'), 'GLOBAL_ID']
    mark = (df['STATUS'] == 'Completed - Case Closed') & df['GLOBAL_ID'].isin(restricted) & ~df['GLOBAL_ID'].isin(released)
    df.loc[mark, 'STATUS'] += ' - Land Use Restrictions'
    return df

def select_columns(df, column_mapping,columns_to_use):
    df = df.rename(columns=column_mapping)
    return df[columns_to_use]

def load_and_select(source_folder, column_mapping, columns_to_use):
    df = load_sites(source_folder)
    if source_folder == cg.Geotracker_folder:
        df = add_address(df)
        df = mark_land_use_restrictions(df)
    df = select_columns(df, column_mapping, columns_to_use)
    df['SOURCE'] = source_folder # Add a SOURCE column based on the folder name
    print(f'Loaded {source_folder} with {len(df)} rows')
    return df

if __name__ == '__main__':
    Envirostor_df = load_and_select(cg.Envirostor_folder, cg.Envirostor_columns_mapping, cg.Envirostor_columns_to_use)
    Geotracker_df = load_and_select(cg.Geotracker_folder, cg.Geotracker_columns_mapping, cg.Geotracker_columns_to_use)
    combined = pd.concat([Envirostor_df,Geotracker_df], ignore_index=True)
    print(f'Combined dataset has {len(combined)} rows')
