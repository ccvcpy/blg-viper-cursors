# BLG Viper — 파란 뱀 픽셀 애니메이션 커서

[中文](../README.md) · [English](README.en.md) · [日本語](README.ja.md) · **한국어**

파란색과 분홍색 BLG 유니폼을 입은 SD 캐릭터 바이퍼와 작은 파란 뱀을 테마로 만든 비공식 팬 작품입니다. **18가지 상태, 상태별 4프레임, 32×32 / 48×48 / 64×64 크기**를 제공합니다. 이미지 제작에 AI를 활용했으며, 프레임 분리와 클릭 위치 조정 및 확인을 진행했습니다.

![애니메이션 미리 보기](preview.gif)

## 다운로드

**[v1.0 전체 플랫폼 ZIP 다운로드](https://github.com/ccvcpy/blg-viper-cursors/releases/download/v1.0/blg_viper_blue_snake_PixelCursors_AllOS_Release.zip)** · [릴리스 페이지](https://github.com/ccvcpy/blg-viper-cursors/releases/tag/v1.0)

위 ZIP을 다운로드하세요. GitHub가 자동으로 생성하는 “Source code” 파일은 설치용 패키지가 아니라 프로젝트 소스입니다.

## Windows 10 / 11

1. ZIP의 압축을 풀고 `Windows_一键图形安装器_blg_viper_blue_snake_Setup.exe`를 실행합니다.
2. **安装 48×48 · 推荐**(48×48 설치 · 권장)을 클릭합니다. **安装 64×64 · 大号**는 큰 크기, **安装 32×32 · 迷你**는 작은 크기입니다.
3. 최초 설치 시 현재 커서가 자동으로 백업됩니다. 이전 커서로 돌아가려면 설치 프로그램을 다시 열고 **还原安装前的旧指针**(설치 전 커서 복원)을 클릭하세요. **恢复 Windows 默认**는 Windows 기본 커서로 복원하는 버튼입니다.

대체 설치 방법: `Windows_绿包备用/win_48px/`의 `Install_48px.bat`를 실행합니다.

설치 프로그램의 화면 언어는 현재 중국어입니다. Windows에는 시스템 커서 17종이 적용됩니다. 추가 잡기/드래그 상태는 미리 보기와 macOS/Linux 패키지에서 사용할 수 있습니다. Windows에는 이에 해당하는 전역 시스템 커서 항목이 없습니다.

## macOS

1. [Mousecape](https://github.com/alexzielenski/Mousecape/releases)를 설치합니다.
2. `File → Import Cape…`에서 `macOS_Mousecape/`의 `.cape` 파일을 가져옵니다.
3. 가져온 테마를 마우스 오른쪽 버튼으로 클릭하고 **Apply**를 선택합니다.

1× 및 2× Retina 이미지를 포함합니다. 파일 형식은 확인했으나 실제 Mac에서의 동작은 검증하지 않았습니다.

## Linux

압축을 푼 패키지에서 다음을 실행합니다.

```bash
bash Linux_Xcursor/install.sh
```

데스크톱 커서 설정에서 **BLG-Viper-Blue-Snake**를 선택합니다. 32/48/64/96 크기의 Xcursor 리소스를 포함하며, 지원 여부는 데스크톱 환경에 따라 다릅니다. 파일 형식은 확인했으나 실제 Linux 데스크톱에서의 동작은 검증하지 않았습니다.

## 미리 보기와 다시 빌드하기

ZIP에는 오프라인 브라우저 체험 페이지, 1080p GIF, 클릭 위치 확인 이미지도 포함되어 있습니다. 소스를 받은 경우 브라우저에서 `docs/playground.html`을 열면 됩니다. [확인 이미지](hotspots.png)의 청록색 원은 실제 클릭 위치를 나타냅니다.

다시 빌드하려면 Python 3.10 이상, Pillow, NumPy가 필요합니다. 저장소 최상위 폴더에서 다음 명령을 실행하세요.

```bash
python -m pip install -r requirements.txt
python scripts/build_cursor_pack.py --config cursor_config.json
python scripts/calibrate_cursor_pack.py
python scripts/export_showcase_gif.py --config cursor_config.json
python scripts/build_windows_installer.py --config cursor_config.json
```

Windows 실행 파일을 만들려면 Windows의 .NET Framework C# 컴파일러가 필요합니다. 결과물은 `dist/`, 미리 보기는 `preview/`에 저장됩니다. 원본 스프라이트 시트 6장이 포함되어 있어 이미지를 다시 생성하지 않고 빌드할 수 있습니다.

## 출처

인물의 초상, BLG 상표 및 참고 그림의 권리는 각 권리자에게 있습니다. 전체 미술 자료에 대한 별도의 오픈 라이선스는 선언하지 않았습니다.
