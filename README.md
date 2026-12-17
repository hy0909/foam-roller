# 폼롤러 운동방법

폼롤러 운동 15가지를 그림으로 정리한 안내 페이지입니다.

2D 탭은 손그림 선화이고, 3D 탭(주소 뒤에 `#3d`)에서는 같은 15동작을 3D 인체로 돌려 볼 수 있습니다. 3D 탭에는 롤러 없이 하는 요가 스트레칭 3가지(16 뒤집힌 거북자세, 17 마첸드라 자세, 18 소머리 자세)가 더 있습니다. 3D 그리기에는 three.js(MIT 라이선스, CDN)를 씁니다.

웹사이트: https://hy0909.github.io/foam-roller/

## 3D 인체 모델(body.glb)

- 출처: 「Base Female - Game Ready - Rigged - Low Poly - Colourly」, 작가 arte_art, TurboSquid
  https://www.turbosquid.com/3d-models/3d-base-female-game-ready-rigged-low-poly-colourly-2570830
- 라이선스: TurboSquid 표준 라이선스(Standard License). 모델을 그대로 따로 빼 갈 수 있게 배포하면 안 되기 때문에, 원본 파일(.blend, .fbx, .glb, 원본 텍스처)은 이 저장소에 넣지 않습니다. 저장소에는 옷·색·머리 모양을 바꾸고 텍스처를 줄여 다시 만든 압축 `body.glb`만 들어 있습니다.
- 만드는 법: 원본을 저장소 밖 폴더에 풀어 두고 `tools/build_colourly.py`를 Blender 백그라운드 모드로 실행합니다. Blender 4.2 이상에서 확인했습니다.

```
/Applications/Blender.app/Contents/MacOS/Blender -b <원본 폴더>/colourly_female_base_final.blend \
  --python tools/build_colourly.py -- <원본 폴더> body.glb
```

스크립트가 만드는 순서는 이렇습니다.

1. 뼈 이름을 이 페이지가 쓰는 이름(pelvis, spine_01, upperarm_l, index_01_l …)으로 바꿉니다. 얼굴, 몸 비율, 가슴, 손발은 원래 모델 그대로 둡니다.
2. 원래 속옷 아랫도리는 지우고, 브라탑은 크롭 탑으로 칠합니다.
3. 몸 메시를 허리와 발목 높이에서 잘라 그 사이를 하이웨이스트 레깅스 재질로 나눕니다.
4. 단발 아랫부분을 머리에 붙게 끌어올리고 뒤통수에 번을 얹습니다.
5. 원래 텍스처의 명암은 살리고 색만 매트 파스텔(피치 피부, 세이지 탑, 더스티 블루 레깅스, 모카 머리)로 바꿔 1024px 이하 JPEG로 줄입니다. 이 중간 텍스처도 원본 폴더 안에 둡니다.
6. Draco로 압축해 `body.glb`(약 0.4MB)로 내보냅니다. 페이지는 three.js의 DRACOLoader로 이 파일을 풉니다.

## 자세 고치기

자세 데이터는 `index.html`의 `POSES` 배열에 있습니다. 마디마다 화면에서 가리키는 방향을 각도로 적고, 바닥과 롤러에 닿을 부위를 적어 둡니다. 화면을 열면 높이와 몇몇 관절을 계산해 몸을 바닥과 롤러에 붙입니다. 마디 이름과 뼈 이름의 대응은 `index.html`의 `SEG` 표에 있습니다. 다른 리그로 바꿀 때는 이 표와 `SEG_TIP` 표만 새 뼈 이름으로 고치면 자세 데이터는 그대로 쓸 수 있습니다.

롤러 없는 자세는 `roller:null`로 적습니다. `steps`에 단계 자세 번호를 적으면(16번) 그 단계를 차례로 지나 완성 자세에서 잠시 멈추는 짧은 동작을 되풀이해 보여 줍니다. `camAz`는 처음 보는 방향(도)입니다.

손가락은 자세마다 저절로 굽힙니다. 바닥을 짚는 손은 거의 펴고, 롤러 위 손은 살짝, 나머지는 편하게 조금 굽힙니다. 다르게 하려면 `fing:{l:1.0, r:1.0}`처럼 마디당 굽힘(라디안)을 적습니다. 18번은 이 값으로 손가락을 걸어 맞잡습니다.
