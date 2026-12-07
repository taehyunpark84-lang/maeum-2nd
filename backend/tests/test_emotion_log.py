"""감정 기록은 채팅 삭제 후 메시지 번호가 재사용돼도 회원/방별로 보존돼야 합니다."""
import time
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from app.db import Base, User, Conversation, Message, MessageEmotion, EmotionLog, uid
from app import emotion_log, mailer


def test_reused_message_id_does_not_overwrite_retained_emotions():
    engine=create_engine('sqlite://')
    Base.metadata.create_all(engine)
    factory=sessionmaker(engine)
    users=[]
    with factory() as db:
        for emotion in ('슬픔','기쁨'):
            user=User(id=uid(),username=uid(),nickname='합성',password_hash='unused')
            db.add(user);db.flush();users.append(user.id)
            room=Conversation(id=uid(),user_id=user.id,place_id='forest')
            db.add(room);db.flush()
            message=Message(id=1,session_id=room.id,role='user',request_id=uid(),text='합성')
            db.add(message);db.flush()
            row=MessageEmotion(message_id=1,session_id=room.id,status='agreed',final_emotion=emotion,
                               created=time.time(),updated=time.time())
            emotion_log.sync_message(db,row)
            db.delete(message);db.commit()
        records=list(db.scalars(select(EmotionLog).order_by(EmotionLog.id)))
        assert [(r.user_id,r.emotions) for r in records]==[(users[0],'슬픔'),(users[1],'기쁨')]
    engine.dispose()


def test_missing_smtp_does_not_print_recipient_or_recovery_code(monkeypatch,capsys):
    monkeypatch.setattr(mailer,'configured',lambda:False)
    with pytest.raises(RuntimeError):
        mailer.send('synthetic@example.com','합성','123456')
    assert capsys.readouterr().out==''
