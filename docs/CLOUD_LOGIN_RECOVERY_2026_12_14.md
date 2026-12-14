# 클라우드 로그인 장애 복구 — 2026-12-14

## 원인

스마트폰 APK 로그인 시 일반 서버 오류가 표시된다는 사용자 요청으로 확인했습니다. 외부 health HTTP 502, 내부 API 포트 응답 없음. API(maeum-api)와 그림 작업자(maeum-worker)는 inactive였으며 Nginx/MySQL/감정 서버는 active였습니다. VM 디스크 여유 7.6GB로 디스크 부족은 아니었습니다.

systemd 기록상 2026-12-08 15:34:47~49 KST에 두 서비스가 정상 중지됐습니다(Result=success, SIGTERM 상태). 두 서비스는 이미 enabled/Restart=on-failure였으며 정상 중지에는 실패 재시작 정책이 적용되지 않습니다. 누가 어떤 목적으로 중지했는지는 확인하지 않았으며 앱 코드 충돌로 단정하지 않습니다.

## 복구·검증

- 기존 운영 venv에서 DB SELECT 1과 migration r127_shared_post_poem 확인. 대기/실행 중 그림 작업 0건.
- 중지된 API/worker만 systemctl start. DB·Nginx·감정 서버는 재시작하지 않았습니다. 코드·환경·키·DB 스키마·사용자 기록 변경 및 재배포 없음.
- API/worker active/running, NRestarts=0. 다른 세 서비스도 active.
- 노트북에서 TLS 검증을 유지한 외부 https://34.158.202.133/health: HTTP 200, status=ok / ai_mode=openai.
- 존재하지 않는 합성 계정으로 외부 POST /auth/login: 정상적인 인증 실패 401 확인(500/502 아님). 실제 사용자 ID/비밀번호를 요청하거나 사용하지 않았습니다. 검증을 위해 계정을 만들지 않았습니다.
- 복구 확인 구간의 API/worker ERROR/CRITICAL/Traceback 0개. 실제 사용자의 유효한 자격증명 로그인과 휴대폰 조작은 사용자 재확인이 필요합니다.
- 원본 SSH 키 권한/내용을 유지하고 Git 제외 임시 복사본만 제한된 권한으로 사용한 뒤 삭제했습니다. 원문 대화·토큰·키는 출력하지 않았습니다.

앱에서 다시 로그인하면 됩니다. 이번 조치는 서버 실행 상태 복구이므로 APK 재빌드·재설치는 필요하지 않습니다. 운영 서비스 중지는 요청이 있을 때만 수행하며, 로그인 확인을 위해 사용자 비밀번호를 채팅에 전달할 필요가 없습니다.
