try:
    from nsepython import *
    print(nse_eq("RELIANCE"))

    from jugaad_data.nse import stock_df
    import datetime
    df = stock_df(symbol="RELIANCE", from_date=datetime.date(2024,1,1),
                  to_date=datetime.date(2024,1,31), series="EQ")
    print(df.head())
    
    print("\nBOTH LIBRARIES WORKING")
except Exception as e:
    import traceback
    print("FAILED:", str(e))
    traceback.print_exc()
