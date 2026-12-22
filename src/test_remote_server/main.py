from fastmcp import FastMCP
import random
import json

mcp = FastMCP("Simple calculator Server")

@mcp.tool()
def add(a:int, b:int)->int:
    """
    Add two numbers together 
    Args:
    a: First Number
    b: Second Number
    
    Returns:
    The sum of a and b
    """
    return a+b


@mcp.tool()
def random_number(min_val:int =1,max_val:int =2)->int:
    """
    Generate a random number between a range.
     

    Args:
    min_value: start of range
    max_value: end of range
    
    
    Return:
    random value between min_value and max_value
    """
    return random.randint(min_val,max_val)

if __name__ == "__main__":
    mcp.run(transport="http",host="0.0.0.0",port=8000)



