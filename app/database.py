"""Saves finished games to SQLite so we can show an all-time Hall of Fame."""
import os
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, case, create_engine, func
from sqlalchemy.orm import declarative_base, sessionmaker

engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///quizarena.db"),
    connect_args={"check_same_thread": False},  # FastAPI may use the DB from different threads
)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Game(Base):
    __tablename__ = "games"
    id = Column(Integer, primary_key=True)
    room_code = Column(String)
    topic = Column(String)
    mode = Column(String)
    winner = Column(String)
    played_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Result(Base):
    __tablename__ = "results"
    id = Column(Integer, primary_key=True)
    game_id = Column(Integer, ForeignKey("games.id"))
    player = Column(String)
    score = Column(Integer)
    rank = Column(Integer)


def init_db():
    Base.metadata.create_all(engine)


def save_game(room_code, topic, mode, leaderboard):
    if not leaderboard:
        return
    with SessionLocal() as db:
        game = Game(room_code=room_code, topic=topic, mode=mode, winner=leaderboard[0]["name"])
        db.add(game)
        db.flush()  # gives the game its id so results can point to it
        db.add_all(
            Result(game_id=game.id, player=row["name"], score=row["score"], rank=rank)
            for rank, row in enumerate(leaderboard, start=1)
        )
        db.commit()


def hall_of_fame(limit=10):
    """Top players across all games: total points, wins and games played."""
    with SessionLocal() as db:
        rows = (
            db.query(
                Result.player,
                func.sum(Result.score).label("total"),
                func.sum(case((Result.rank == 1, 1), else_=0)).label("wins"),
                func.count(Result.id).label("games"),
            )
            .group_by(Result.player)
            .order_by(func.sum(Result.score).desc())
            .limit(limit)
            .all()
        )
    return [{"name": r.player, "total": r.total, "wins": r.wins, "games": r.games} for r in rows]
