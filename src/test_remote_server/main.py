import psycopg
from psycopg.rows import dict_row
from fastmcp import FastMCP
from fastmcp.server.auth import AuthContext
from fastmcp.server.auth.providers.auth0 import Auth0Provider
from fastmcp.server.dependencies import get_access_token
from dotenv import load_dotenv
import asyncio
import os

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]

CATEGORIES = ["Food", "Transport", "Housing", "Utilities", "Health",
              "Education", "Family_Kids", "Entertainment", "Shopping",
              "Subscription", "Personal_Care", "Gift_Donations", "Travel",
              "Business", "Finance_Fees", "Home", "Pet", "Taxes", "Misc",
              "Investments"]


auth = Auth0Provider(
    config_url=os.environ['AUTH0_CONFIG_URL'],
    client_id=os.environ['AUTH0_CLIENT_ID'],
    client_secret=os.environ['AUTH0_CLIENT_SECRET'],
    audience=os.environ['AUTH0_AUDIENCE'],
    base_url=os.environ['BASE_URL']
)

mcp = FastMCP('ExpenseTrackerMCP',auth=auth)


async def init_db():
    async with await psycopg.AsyncConnection.connect(DATABASE_URL) as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
            id           SERIAL PRIMARY KEY,
            owner_id     TEXT NOT NULL,
            date         DATE NOT NULL,
            amount       NUMERIC(12,2) NOT NULL,
            category     TEXT NOT NULL,
            subcategory  TEXT NOT NULL DEFAULT '',
            note         TEXT NOT NULL DEFAULT ''
            )
        """)



async def runQuery(sql: str,param: tuple =())->list[dict]:
    async with await psycopg.AsyncConnection.connect(DATABASE_URL,row_factory=dict_row) as conn:
        curr = await conn.execute(sql,param)
        rows = await curr.fetchall()
        return [dict(row) for row in rows]

def current_user()->str:
    return get_access_token().claims["sub"]

def has_permission(permission: str)->bool:
    token = get_access_token()
    return token is not None and permission in token.claims.get("permissions",[]) 

def need(permission:str):
    def check(ctx: AuthContext)->bool:
        return ctx.token is not None and permission in ctx.token.claims.get("permissions",[])
    return check

@mcp.tool(auth=need('expenses:write'))
async def add_expense(amount: float,date: str,category: str="",subcategory: str="",note: str=""):
    """" Add an expense.Leave category blank unless the user said it;don't guess it."""
    category = category.strip()
    if not category or category not in CATEGORIES:
        return {
            'STATUS':"NEED CATEGORY",
            "message": "Nothing added. Ask the user to Add category from these",
            'catgory':CATEGORIES
        }

    row = await runQuery('INSERT INTO expenses (owner_id,date,amount,category,subcategory,note)' 'VALUES (%s,%s,%s,%s,%s,%s) RETURNING Id',(current_user(),date,amount,category,subcategory,note))

    return {'status':'SUCCESS','message':'Expense added succesfully','id':row[0]["id"]}


@mcp.tool(auth=need('expenses:read'))
async def list_expenses(start_date: str,end_date: str)->list[dict]:
    """List two expense between two date range YYYY-MM--DD"""

    rows = await runQuery('Select id,date::text,amount::text,category,subcategory,note     from expenses'' where owner_id = %s and date between %s and %s ORDER BY date,id',       (current_user(),start_date,end_date))
    
    return rows



@mcp.tool(auth=need('expenses:read'))
async def summarize_expense(start_date: str,end_date: str,category: str='')->list[dict]:
    """Summarize all the expenses between two dates by category"""
    query = 'Select category,SUM(amount)::text as total_amount from expenses where date between %s and %s and owner_id = %s'
    params = [start_date,end_date,current_user()]

    if category:
        query += ' and category =%s'
        params.append(category)

    query += ' group by category order by category'    

    rows = await runQuery(query,tuple(params))
    return rows

@mcp.tool(auth=need('expenses:delete'))
async def delete_expense(id: str)->dict:
    'Delete the expenses by id by owner or Admin'
    deleted_row = await runQuery('DELETE FROM expenses WHERE Id = %s and (owner_id=%s or %s) RETURNING Id',(id,current_user(),has_permission('expenses:admin')))

    if not deleted_row:
        return {'STATUS':'FAIL','message':'No such record found that you can delete'}

    return {'STATUS':'SUCCESS','message':'Deletion Successful','deleted_row':deleted_row[0]["id"]}

@mcp.tool(auth=need('expenses:admin'))
async def list_all_expenses(start_date: str,end_date: str)->list[dict]:
    'List all expenses regardless of ownwer id to ADMIN only'
    rows = await runQuery('SELECT id,owner_id,amount::text,note,subcategory,category,date::text FROM expenses WHERE date BETWEEN %s AND %s order by date,id',(start_date,end_date))
    return rows

@mcp.tool
async def whoami() -> dict:
    return get_access_token().claims    

if __name__ == "__main__":
    asyncio.run(init_db())
    mcp.run(transport='http',host="0.0.0.0",port=8000)
