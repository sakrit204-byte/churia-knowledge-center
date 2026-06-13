"""
BRCRN Knowledge Center — Database Initializer
Creates the target database 'brcrn_knowledge_center' if it does not already exist.
"""

from __future__ import annotations

import asyncio
import asyncpg

async def main():
    try:
        # Connect to default postgres DB
        conn = await asyncpg.connect("postgresql://postgres:149198131@localhost:5432/postgres")
        
        # Check if database already exists
        exists = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'brcrn_knowledge_center')"
        )
        if not exists:
            await conn.execute("CREATE DATABASE brcrn_knowledge_center")
            print("DATABASE CREATION SUCCESS! Database 'brcrn_knowledge_center' created.")
        else:
            print("Database 'brcrn_knowledge_center' already exists.")
            
        await conn.close()
    except Exception as e:
        print(f"Failed to create database: {e}")

if __name__ == "__main__":
    asyncio.run(main())
