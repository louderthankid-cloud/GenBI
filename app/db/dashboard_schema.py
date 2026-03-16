from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncEngine


async def create_dashboard_tables(engine: AsyncEngine) -> None:
    """
    Создает структуру таблиц для дашбордов, виджетов и исторических данных (снапшотов).
    """
    commands = [
        # Таблица Дашбордов
        """
        CREATE TABLE IF NOT EXISTS dashboards (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            title VARCHAR(255) NOT NULL,
            description TEXT,
            is_favorite BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """,
        # Таблица Виджетов
        """
        CREATE TABLE IF NOT EXISTS widgets (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            dashboard_id UUID NOT NULL REFERENCES dashboards(id) ON DELETE CASCADE,
            title VARCHAR(255),
            
            -- sql запрос
            sql_query TEXT NOT NULL,
            
            -- параметры контента виджета
            chart_type VARCHAR(50),   -- 'bar', 'line', 'metric'
            chart_config JSONB,       -- Цвета, оси, легенды
            
            -- инсайт от ллм
            insight_text TEXT,
            
            -- Расположение на сетке (x, y, w, h), пока не реализовано никак на фронте
            layout_config JSONB DEFAULT '{"x": 0, "y": 0, "w": 6, "h": 4}',
            
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """,
        # Таблица Снапшотов (данные в виджетах)
        """
        CREATE TABLE IF NOT EXISTS widget_snapshots (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            widget_id UUID NOT NULL REFERENCES widgets(id) ON DELETE CASCADE,
            
            data JSONB NOT NULL,     
            row_count INT,            
            execution_time_ms INT,    
            
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """,
    ]

    async with engine.begin() as conn:
        for cmd in commands:
            await conn.execute(text(cmd))
