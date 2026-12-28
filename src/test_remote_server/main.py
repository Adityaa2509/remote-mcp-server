from fastmcp import FastMCP,Context
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Use a writable directory on the remote server
DB_PATH = os.getenv("DB_PATH", "/tmp/expense.db")
CATEGORIES_PATH = os.path.join(os.path.dirname(__file__),"categories.json")

mcp = FastMCP("ExpenseTracker")

CATEGORIES = ["Food","Transport","Housing","Utilities","Health",
              "Education","Family_Kids","Entertainment","Shopping",
              "Subscription","Personal_Care","Gift_Donations","Travel",
              "Business","Finance_Fees","Home","Pet","Taxes","Misc",
              "Investments"]

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL, 
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            subcategory TEXT DEFAULT '',
            note TEXT DEFAULT ''
            )
        """
        )


init_db()

@mcp.tool()
async def add_expense(date,amount,category,ctx: Context,subcategory="",note=""):
    '''Add the expense in the DB.Leave the category empty unless the user said it; never guess it.'''
    
    if category not in CATEGORIES:
        r = await ctx.elicit(f"Which category for Rs {amount} on {date}?",
                             response_type=CATEGORIES)
        if r.action != 'accept':
            return {'status': 'CANCELLED', 'message': f'Nothing added, user chose {r.action}'}
        category = r.data
    
    with sqlite3.connect(DB_PATH) as conn:
        curr = conn.execute('''
            INSERT INTO expenses(date,amount,category,subcategory,note) values (?,?,?,?,?) 
        ''',(date,amount,category,subcategory,note))
        return {'status':'OK','successMessage':'SUCCESS','id':curr.lastrowid,'category':category}
    

@mcp.tool()
async def list_expense(start_date,end_date):
    '''List the expenses from db withing the date range'''
    with sqlite3.connect(DB_PATH) as conn:
        curr = conn.execute("""
            SELECT id,date,amount,category,subcategory,note from expenses where date between ? and ? order by id ASC
        """,(start_date,end_date))
        cols = [d[0] for d in curr.description]
        result =  [dict(zip(cols,r)) for r in curr.fetchall()]
        return {'status':'OK','successMessage':'SUCCESS','result':result}


@mcp.tool()
async def summarize_expense(start_date,end_date,category=None):
    '''Summarize and total  the expense by category with given date range'''

    query = '''SELECT category,SUM(amount) as expense from expenses where date between ?    and ? '''    
    params = [start_date,end_date]
    if category:
        query += '''AND category = ? '''
        params.append(category)

    query += '''GROUP BY category ORDER BY category asc ''' 

    with sqlite3.connect(DB_PATH) as conn:
        curr = conn.execute(query,params)
        cols = [d[0] for d in curr.description]
        result = [dict(zip(cols,r)) for r in curr.fetchall()]
        return {'status':'OK','successMessage':'SUCCESS','result':result}


@mcp.resource("expense://categories",mime_type='application/json')
def categories():
    with open(CATEGORIES_PATH,"r",encoding="utf-8") as f:
        return f.read()



if __name__ == "__main__":
    mcp.run(transport="http",host="0.0.0.0",port=8000)



