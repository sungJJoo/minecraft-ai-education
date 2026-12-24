# 저장소 작업 규칙

- 커밋의 작성자(author)와 커미터(committer)는 저장소 주인으로 한다. 커밋하기 전에 `git log -1 --format='%an <%ae>'` 로 나온 이름과 이메일을 `git config user.name`, `git config user.email` 에 넣는다.
- 커밋 메시지에는 바뀐 내용만 적는다. 공동 작성자 줄, 세션 링크, 도구 이름 같은 꼬리줄을 붙이지 않는다. PR 본문도 같다.
- 이미 올라간 기록은 저장소 주인이 말하기 전에는 고치지 않는다.
