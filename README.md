<p align="center"><img src="data/icons/io.github.LongCX.WineGui.svg" width="96" alt=""></p>

<h1 align="center">Wine GUI</h1>

<p align="center"><b>Chạy phần mềm Windows trên Ubuntu — gõ tiếng Việt không mất chữ, chữ có dấu không thành ô vuông.</b></p>

<p align="center"><b>Tiếng Việt</b> · <a href="README.en.md">English</a></p>

![Thả tệp cài đặt vào Wine GUI rồi mở ứng dụng](docs/images/demo.gif)

<p align="center"><sub>Cài một phần mềm kế toán mẫu (tự viết để minh hoạ) rồi mở nó lên. Tua nhanh 2 lần.</sub></p>

Chuyển sang Ubuntu nhưng công việc vẫn còn vài phần mềm chỉ có trên Windows? Với người Việt, chạy được mới là một nửa: còn phải **gõ được tiếng Việt** và **đọc được chữ**. Wine GUI lo cả ba. Thả tệp `.exe` hoặc `.msi` vào cửa sổ, làm theo bộ cài, xong: ứng dụng nằm trong menu như mọi ứng dụng khác.

## Làm tốt cho người Việt

### Zalo: gõ được tiếng Việt, dùng ổn định

Công việc và gia đình đều nhắn qua Zalo? Tải bộ cài Zalo cho Windows từ trang chính thức, thả vào Wine GUI là có Zalo trong menu ứng dụng. Gõ tiếng Việt có dấu được, dùng hằng ngày ổn định. Nếu phần gọi điện của Zalo bị sập lúc khởi động, Wine GUI để nó đóng ngay nên Zalo không bị kẹt.

<sub>Cuộc gọi (micro, loa, camera) chưa được kiểm thử. Zalo không đi kèm Wine GUI; Wine GUI là dự án độc lập, không liên kết với Zalo hay VNG.</sub>

### Gõ tiếng Việt không mất chữ, không nhảy chữ

Gõ kiểu không gạch chân trong phần mềm Windows chạy trên Wine hay bị mất hoặc đảo chữ khi ứng dụng hơi bận. Wine GUI sửa lỗi này cho **fcitx5** (Ngó Sen, Unikey…) và **IBus**, không cần cấu hình gì. [Lỗi nằm ở đâu và đo thế nào](docs/language-patches.md#gõ-tiếng-việt-imewinegui-imec).

### Phần mềm đời cũ dùng `.VnTime`, `VNI-Times`

Phần mềm kế toán, sổ sách viết từ thời trước Unicode thường hiện "PhiÕu thu tiÒn mÆt". Wine GUI có sẵn font thay thế cho `.VnTime`, `.VnArial`, `.VnCourier New` (TCVN3) và `VNI-Times`, `VNI-Helve` (VNI), tự nhận ra phần mềm cần chúng, và cho bạn gõ thẳng vào đó.

![Cùng một đoạn chữ .VnTime và VNI, trước và sau khi vá](docs/images/chu-cu.png)

### Dấu tiếng Việt đầy đủ, emoji có màu

| Wine 11 nguyên bản | Qua Wine GUI |
| --- | --- |
| ![Trước khi vá](docs/images/chu-truoc.png) | ![Sau khi vá](docs/images/chu-sau.png) |

Chữ Hàn, Nhật, Trung cũng hiện đúng. Emoji có màu trong ứng dụng vẽ chữ bằng DirectWrite, như ứng dụng Electron.

## Và những việc bạn không phải tự làm

- **Mỗi ứng dụng một môi trường riêng.** Ứng dụng này hỏng không kéo theo ứng dụng khác; gỡ là sạch.
- **Môi trường gọn.** Thư viện của Wine được dùng chung thay vì chép lại cho từng ứng dụng.
- **Tự thêm thư viện còn thiếu** như .NET, Visual C++, Visual Basic 6. DXVK, DirectX, font Microsoft cài bằng một nút.
- **Thêm font và DLL của riêng bạn** cho từng ứng dụng, bỏ ra lúc nào cũng được.
- **Trang Kiểm tra máy** chỉ ra Wine, font, Vulkan còn thiếu và cài giúp.
- **Giao diện tiếng Việt** khi máy đặt tiếng Việt, tiếng Anh trong các trường hợp còn lại.

| Ứng dụng của bạn | Đang cài | Thư viện và font |
| --- | --- | --- |
| ![Danh sách ứng dụng](docs/images/thu-vien.png) | ![Đang cài một ứng dụng](docs/images/cai-dat.png) | ![Thư viện và font](docs/images/thu-vien-font.png) |

## Đo được

Đo ngày 28/12/2026 trên Intel Core i5-12400, trong container Ubuntu 24.04 với Wine 11.0. Mỗi số thời gian là trung vị của 3 lần.

| Một môi trường cho một ứng dụng | Wine thường (`wineboot`) | Wine GUI |
| --- | --- | --- |
| Dung lượng đĩa | 1420 MiB | **182 MiB**, cộng 7 MiB dùng chung cho mọi ứng dụng |
| Thời gian tạo | 10,5 giây | 11,2 giây |

Với 10 ứng dụng, đó là khoảng 1,8 GB thay vì 13,9 GB. Đổi lại, tạo môi trường **chậm hơn một chút**. Đây không phải phép đo tốc độ chạy ứng dụng.

| Số ký tự **không vẽ được** (font Tahoma, GDI: nút bấm, menu) | Wine 11.0 | Wine GUI |
| --- | --- | --- |
| Tiếng Việt (135 ký tự) | 96 | **0** |
| Hàn, Nhật, Trung (640) | 640 | **0** |
| Emoji (105) | 105 | **0** |

## Cài đặt

Cần Ubuntu 24.04 trở lên, máy 64-bit. Tải tệp `.deb` ở [trang phát hành](https://github.com/LongCX/wine-gui/releases/latest), rồi chạy trong thư mục chứa nó:

```bash
sudo apt install ./wine-gui_*_amd64.deb
```

Mở **Wine GUI** trong menu ứng dụng. Nếu máy chưa có Wine hoặc Wine đã cũ, bấm **Cài Wine** (hoặc **Nâng cấp**): ứng dụng thêm kho WineHQ và cài đúng bản Wine khớp với bản vá.

Tự dựng gói từ mã nguồn:

```bash
sudo apt install gcc gcc-multilib libx11-dev xz-utils
packaging/build-deb.sh        # ra dist/wine-gui_1.0.0_amd64.deb
```

## Dùng

- **Cài:** thả tệp vào cửa sổ, hoặc bấm đúp tệp `.exe` trong trình quản lý tệp.
- **Game:** chọn loại *Game* khi cài để bật sẵn DXVK và Visual C++.
- **Chương trình dòng lệnh:** bấm *Mở* sẽ hiện một cửa sổ gõ lệnh, nằm sẵn trong thư mục của chương trình.
- **Ứng dụng báo thiếu DLL, .NET hay font:** mở trang của ứng dụng, vào *Thư viện và font*.
- **Gõ vào phần mềm `.VnTime`, `VNI-Times`:** đổi bảng mã của bộ gõ sang TCVN3 hoặc VNI. Nếu chữ gõ ra dấu hỏi, chọn *Ngôn ngữ cho ứng dụng cũ* là *Tiếng Việt cũ*.
- **Chữ quá nhỏ:** chỉnh *Độ phóng to* ở trang của ứng dụng.
- **Môi trường Wine bạn đã có:** menu *Vá môi trường Wine có sẵn…*, hoặc `wine-gui fix ~/.wine`.

Dòng lệnh: `wine-gui list`, `wine-gui run MÃ`, `wine-gui fix THƯ_MỤC`.

## Giới hạn

- Gọi thoại và gọi video trong Zalo chưa được kiểm thử.
- Wine không chạy được mọi phần mềm. Cái nào không chạy nổi thì nên dùng máy ảo, ví dụ [WinBoat](https://github.com/winboat-org/winboat).
- Game có chống gian lận ở mức nhân (như Valorant) không chạy được.
- Phần mềm dùng cơ sở dữ liệu Access (`.mdb`) thường chưa chạy được: thư viện Jet của Microsoft chỉ cài được vào môi trường 32-bit, còn Wine GUI tạo môi trường 64-bit.
- Bản vá emoji và ô soạn thảo được biên dịch cho đúng Wine 11.0. Nút *Cài Wine* giữ Wine ở bản này; muốn theo bản mới nhất thì xoá `/etc/apt/preferences.d/wine-gui`. Với bản Wine khác, tiếng Việt vẫn đủ nhưng emoji và chữ Hàn, Nhật, Trung ở vài chỗ có thể là ô vuông.
- Emoji chỉ có màu với DirectWrite. Trong nút bấm, danh sách, ứng dụng .NET, emoji là nét đen trắng.

## Tài liệu kỹ thuật

- [Bản vá ngôn ngữ và bản sửa gõ tiếng Việt](docs/language-patches.md)
- [Thiết kế](docs/design.md)
- [Nhật ký thay đổi](CHANGELOG.md)

## Ủng hộ dự án

Wine GUI miễn phí, và mọi tính năng đều nằm trong bản mã nguồn mở. Nếu nó giúp bạn đỡ tốn thời gian, bạn có thể góp sức bằng hai cách:

- **[Ủng hộ tiền](https://github.com/sponsors/LongCX).** Góp công sức duy trì và kiểm thử dự án.
- **Kể lại ứng dụng của bạn chạy ra sao.** [Phản hồi](https://github.com/LongCX/wine-gui/issues) về phần mềm, bộ gõ và máy thật rất quý. Một ngôi sao cho repo cũng vậy.

Đây là khoản ủng hộ tự nguyện, không kèm cam kết hỗ trợ hay quyền quyết định tính năng.

## Giấy phép

Mã của Wine GUI theo [Apache-2.0](LICENSE). Các phần đi kèm giữ giấy phép riêng:

- Font (dựng từ Noto, Liberation, Carlito): [SIL Open Font License 1.1](LICENSES/OFL-1.1.txt).
- Thư viện Wine đã vá (`data/dlls`), các bản vá (`patches`) và winetricks: [LGPL 2.1 trở lên](LICENSES/LGPL-2.1.txt).
