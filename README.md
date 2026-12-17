# 폼롤러 운동방법

폼롤러 운동 15가지를 그림으로 정리한 안내 페이지입니다.

2D 탭은 손그림 선화이고, 3D 탭(주소 뒤에 `#3d`)에서는 같은 15동작을 3D 인체로 돌려 볼 수 있습니다. 3D 그리기에는 three.js(MIT 라이선스, CDN)를 씁니다.

웹사이트: https://hy0909.github.io/foam-roller/

## 3D 인체 모델(body.glb)

- 출처: MakeHuman 기본 메시, 체형 타깃, game_engine 리그와 뼈 가중치. Blender 확장 MPFB 2.0.18에 들어 있는 에셋입니다.
- 라이선스: CC0 1.0. 기본 메시 파일에 "2020년 9월 CC0로 공개"라고 적혀 있고, 가중치 파일에도 `"license": "CC0"`가 들어 있습니다. MPFB 프로그램 자체는 GPL-3.0이지만, 이 저장소에는 MPFB 코드가 들어 있지 않고 만든 결과물만 들어 있습니다.
- 만드는 법: `tools/build_body.py`를 Blender 백그라운드 모드로 실행합니다. Blender 4.2 이상과 MPFB 확장이 필요합니다.

```
/Applications/Blender.app/Contents/MacOS/Blender -b --python tools/build_body.py
```

스크립트는 성인 여성 체형으로 사람을 만들고 리그를 넣습니다. 몸에는 피부, 크롭 탑, 하이웨이스트 레깅스 재질을 나눠 칠합니다. 두피를 복사해 둥근 번 머리를 만들고, 얼굴 이목구비는 살짝 눌러 단순하게 다듬습니다. 마지막으로 결과를 `body.glb`로 내보냅니다.

## 자세 고치기

자세 데이터는 `index.html`의 `POSES` 배열에 있습니다. 마디마다 화면에서 가리키는 방향을 각도로 적고, 바닥과 롤러에 닿을 부위를 적어 둡니다. 화면을 열면 높이와 몇몇 관절을 계산해 몸을 바닥과 롤러에 붙입니다. 마디 이름과 MakeHuman 뼈 이름의 대응은 `index.html`의 `SEG` 표에 있습니다.
