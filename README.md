<p align="center"><img src="data/icons/io.github.LongCX.WineGui.svg" width="96" alt=""></p>

<h1 align="center">Wine GUI</h1>

<p align="center"><b>Chạy phần mềm Windows trên Ubuntu — gõ tiếng Việt không mất chữ, chữ có dấu không thành ô vuông.</b></p>

<p align="center"><b>Tiếng Việt</b> · <a href="README.en.md">English</a></p>

![Thả tệp cài đặt vào Wine GUI rồi mở ứng dụng](docs/images/demo.gif)

<p align="center"><sub>Cài một phần mềm kế toán mẫu (tự viết để minh hoạ) rồi mở nó lên. Tua nhanh 2 lần.</sub></p>

Bạn chuyển sang Ubuntu, nhưng công việc vẫn vướng vài phần mềm chỉ có trên Windows? Với người Việt mình, chạy được mới xong một nửa, còn
phải **gõ được tiếng Việt** và **đọc được chữ** nữa. Wine GUI lo cả ba chuyện đó. Bạn thả tệp cài đặt (`.exe` hoặc `.msi`) vào cửa sổ,
bấm theo bộ cài, thế là ứng dụng nằm trong menu như mọi ứng dụng khác. Bên dưới, nó dùng Wine, phần mềm giúp chạy chương trình Windows
trên Linux.

## Làm tốt cho người Việt

### Zalo: gõ được tiếng Việt, dùng ổn định

Cơ quan nhắn Zalo, gia đình cũng nhắn Zalo? Bạn tải bộ cài Zalo cho Windows từ trang chính thức, thả vào Wine GUI là có Zalo trong menu.
Gõ tiếng Việt có dấu được, dùng hằng ngày ổn định. Lỡ phần gọi điện của Zalo sập lúc khởi động, Wine GUI cho nó đóng ngay để Zalo không
bị kẹt.

<sub>Cuộc gọi (micro, loa, camera) chưa được kiểm thử. Zalo không đi kèm Wine GUI; Wine GUI là dự án độc lập, không liên kết với Zalo hay VNG.</sub>

### Gõ tiếng Việt không mất chữ, không nhảy chữ

Có kiểu gõ không gạch chân dưới chữ. Với phần mềm Windows chạy trên Wine, kiểu này hay làm mất hoặc đảo chữ khi ứng dụng hơi bận. Wine
GUI sửa sẵn lỗi đó cho **fcitx5** (Ngó Sen, Unikey…) và **IBus**, bạn không phải cấu hình gì. Tò mò thì xem
[lỗi nằm ở đâu và đo thế nào](docs/language-patches.md#gõ-tiếng-việt-imewinegui-imec).

### Phần mềm đời cũ dùng `.VnTime`, `VNI-Times`

Phần mềm kế toán, sổ sách viết từ thời chưa có Unicode hay hiện ra kiểu "PhiÕu thu tiÒn mÆt". Wine GUI có sẵn font thay cho `.VnTime`,
`.VnArial`, `.VnCourier New` (bảng mã TCVN3) và `VNI-Times`, `VNI-Helve` (bảng mã VNI). Nó tự nhận ra phần mềm nào cần, và bạn gõ thẳng
vào đó được.

![Cùng một đoạn chữ .VnTime và VNI, trước và sau khi vá](docs/images/chu-cu.png)

### Dấu tiếng Việt đầy đủ, emoji có màu

| Wine 11 nguyên bản | Qua Wine GUI |
| --- | --- |
| ![Trước khi vá](docs/images/chu-truoc.png) | ![Sau khi vá](docs/images/chu-sau.png) |

Chữ Hàn, Nhật, Trung cũng hiện đúng. Emoji có màu trong những ứng dụng vẽ chữ bằng DirectWrite (bộ vẽ chữ đời mới của Windows), ví dụ
ứng dụng Electron.

## Và những việc bạn không phải tự làm

Mỗi ứng dụng được ở riêng một "môi trường", giống như một máy Windows thu nhỏ. Ứng dụng này hỏng không kéo theo ứng dụng khác, gỡ đi là
sạch. Các môi trường dùng chung thư viện của Wine thay vì mỗi cái chép một bản, nên khá gọn.

Ứng dụng thiếu .NET, Visual C++ hay Visual Basic 6 thì Wine GUI tự thêm. Cần DXVK, DirectX hay font Microsoft thì bấm một nút. Bạn cũng
thêm được font và DLL (tệp thư viện của Windows) của riêng mình cho từng ứng dụng, không thích thì bỏ ra.

Máy còn thiếu Wine, font hay Vulkan (phần lo đồ hoạ) thì trang **Kiểm tra máy** sẽ chỉ ra và cài giúp. Máy đặt tiếng Việt thì giao diện
tiếng Việt, còn lại là tiếng Anh.

| Ứng dụng của bạn | Đang cài | Thư viện và font |
| --- | --- | --- |
| ![Danh sách ứng dụng](docs/images/thu-vien.png) | ![Đang cài một ứng dụng](docs/images/cai-dat.png) | ![Thư viện và font](docs/images/thu-vien-font.png) |

## Đo được

Số liệu đo ngày 28/12/2026 trên Intel Core i5-12400, trong container Ubuntu 24.04 với Wine 11.0. Số thời gian là trung vị của 3 lần.

| Một môi trường cho một ứng dụng | Wine thường (`wineboot`) | Wine GUI |
| --- | --- | --- |
| Dung lượng đĩa | 1420 MiB | **182 MiB**, cộng 7 MiB dùng chung cho mọi ứng dụng |
| Thời gian tạo | 10,5 giây | 11,2 giây |

Nói cho dễ hình dung: cài 10 ứng dụng thì tốn khoảng 1,8 GB thay vì 13,9 GB. Đổi lại, tạo môi trường **chậm hơn một chút**. Đây không phải
phép đo tốc độ chạy ứng dụng.

| Số ký tự **không vẽ được** (font Tahoma, GDI: nút bấm, menu) | Wine 11.0 | Wine GUI |
| --- | --- | --- |
| Tiếng Việt (135 ký tự) | 96 | **0** |
| Hàn, Nhật, Trung (640) | 640 | **0** |
| Emoji (105) | 105 | **0** |

## Cài đặt

Bạn cần Ubuntu 24.04 trở lên, máy 64-bit. Tải tệp `.deb` ở [trang phát hành](https://github.com/LongCX/wine-gui/releases/latest), rồi mở
terminal trong thư mục chứa nó và chạy:

```bash
sudo apt install ./wine-gui_*_amd64.deb
```

Xong thì mở **Wine GUI** trong menu ứng dụng. Nếu máy chưa có Wine hoặc Wine đã cũ, bạn bấm **Cài Wine** (hoặc **Nâng cấp**). Ứng dụng sẽ
thêm kho WineHQ và cài đúng bản Wine khớp với bản vá.

Còn nếu muốn tự dựng gói từ mã nguồn:

```bash
sudo apt install gcc gcc-multilib libx11-dev xz-utils
packaging/build-deb.sh        # ra dist/wine-gui_1.0.0_amd64.deb
```

## Dùng

Để cài một phần mềm, bạn thả tệp vào cửa sổ, hoặc bấm đúp tệp `.exe` trong trình quản lý tệp. Là game thì chọn loại *Game* để bật sẵn
DXVK và Visual C++. Với chương trình dòng lệnh, bấm *Mở* sẽ hiện một cửa sổ gõ lệnh, đã ở sẵn trong thư mục của chương trình.

Vài tình huống hay gặp:

- **Ứng dụng báo thiếu DLL, .NET hay font:** mở trang của ứng dụng, vào *Thư viện và font*.
- **Cần gõ vào phần mềm `.VnTime`, `VNI-Times`:** đổi bảng mã của bộ gõ sang TCVN3 hoặc VNI. Gõ ra dấu hỏi thì chọn *Ngôn ngữ cho ứng
  dụng cũ* là *Tiếng Việt cũ*.
- **Chữ bé quá:** chỉnh *Độ phóng to* ở trang của ứng dụng.
- **Bạn đã có sẵn môi trường Wine:** dùng menu *Vá môi trường Wine có sẵn…*, hoặc gõ `wine-gui fix ~/.wine`.

Dòng lệnh: `wine-gui list`, `wine-gui run MÃ`, `wine-gui fix THƯ_MỤC`.

## Giới hạn

Mình nói trước để bạn khỏi mất công:

- Gọi thoại và gọi video trong Zalo chưa được kiểm thử.
- Wine không chạy được mọi phần mềm. Cái nào không chạy nổi thì bạn dùng máy ảo, ví dụ [WinBoat](https://github.com/winboat-org/winboat).
- Game có chống gian lận ở mức nhân hệ điều hành (như Valorant) không chạy được.
- Phần mềm dùng cơ sở dữ liệu Access (`.mdb`) thường chưa chạy được, vì thư viện Jet của Microsoft chỉ cài được vào môi trường 32-bit,
  mà Wine GUI tạo môi trường 64-bit.
- Bản vá emoji và ô soạn thảo được biên dịch cho đúng Wine 11.0, và nút *Cài Wine* giữ Wine ở bản này. Muốn theo bản mới nhất thì xoá
  `/etc/apt/preferences.d/wine-gui`. Với bản Wine khác, tiếng Việt vẫn đủ nhưng emoji và chữ Hàn, Nhật, Trung ở vài chỗ có thể thành ô vuông.
- Emoji chỉ có màu với DirectWrite. Trong nút bấm, danh sách, ứng dụng .NET, emoji là nét đen trắng.

## Tài liệu kỹ thuật

- [Bản vá ngôn ngữ và bản sửa gõ tiếng Việt](docs/language-patches.md)
- [Thiết kế](docs/design.md)
- [Nhật ký thay đổi](CHANGELOG.md)

## Ủng hộ dự án

Wine GUI miễn phí, và tính năng nào cũng nằm trong bản mã nguồn mở. Nếu nó giúp bạn đỡ mất thời gian, bạn có thể góp sức theo hai cách:
[ủng hộ tiền](https://github.com/sponsors/LongCX) để dự án được duy trì và kiểm thử tiếp, hoặc kể xem ứng dụng của bạn chạy ra sao.
[Phản hồi](https://github.com/LongCX/wine-gui/issues) về phần mềm, bộ gõ và máy thật quý lắm. Một ngôi sao cho repo cũng vui rồi.

Ủng hộ là tự nguyện, không kèm cam kết hỗ trợ hay quyền quyết định tính năng.

## Giấy phép

Mã của Wine GUI theo [Apache-2.0](LICENSE). Các phần đi kèm giữ giấy phép riêng:

- Font (dựng từ Noto, Liberation, Carlito): [SIL Open Font License 1.1](LICENSES/OFL-1.1.txt).
- Thư viện Wine đã vá (`data/dlls`), các bản vá (`patches`) và winetricks: [LGPL 2.1 trở lên](LICENSES/LGPL-2.1.txt).
