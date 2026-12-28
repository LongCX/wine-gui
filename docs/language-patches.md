# Bản vá ngôn ngữ và bản sửa gõ tiếng Việt

**Tiếng Việt** · [English](en/language-patches.md)

Vì sao Wine hiện ô vuông, mất chữ khi gõ tiếng Việt? Tài liệu này chỉ ra lỗi nằm ở đâu trong Wine 11.0 và mỗi phần của bản vá sửa điều gì.

## Kết quả đo

Chương trình `tests/winprobe/langprobe.cpp` hỏi Wine xem từng ký tự có vẽ được không, qua bốn cách vẽ chữ của Windows. Bảng dưới là số ký
tự **bị thiếu** với font Tahoma:

| Cách vẽ | Dùng ở | Bộ ký tự | Wine 11.0 | Sau khi vá |
| --- | --- | --- | --- | --- |
| GDI | nút bấm, menu, danh sách | Việt (135) | 96 | 0 |
| | | Hàn (284), Nhật (190), Trung (83) | tất cả | 0 |
| | | emoji (105) | tất cả | 0 |
| GDI+ | ứng dụng .NET | Việt | 92 | 0 |
| | | emoji | tất cả | 0 |
| DirectWrite | Electron, app hiện đại | Việt | 96 | 0 |
| | | emoji | tất cả | 0, đủ màu |

Bảng này đã đo lại cho bản hiện tại, bằng bản 64-bit với font Tahoma. Trong lúc phát triển, bản 32-bit cho kết quả giống vậy, các font
Segoe UI, Arial, Times New Roman, Courier New, Calibri, Consolas, Verdana cũng thế. Ngoại lệ là font bitmap cũ *MS Sans Serif*, còn thiếu
vài chữ Thái, Ả Rập.

## Font (`fonts/`, `winegui/fix.py`)

**Tahoma của Wine không có chữ Việt,** mà đây lại là font mặc định của hộp thoại, và là chỗ mọi font khác mượn chữ. Bộ font đi kèm có một
Tahoma mới, cùng độ rộng chữ, đủ tiếng Việt.

**Linux không có Segoe UI, Consolas, Segoe UI Emoji…** nên bộ font mang theo bản thay thế tự do cho chúng.

**Chromium từ chối font bị đổi tên.** Vì thế tệp font mang tên trung tính, chỉ được đặt tên Windows khi chép vào môi trường của bạn.

**Liberation bị răng cưa** ở cỡ 9–17 pixel, do chính font này yêu cầu tắt làm mượt.

**Font chữ thường không chứa emoji,** giống Windows. Nếu có, chương trình sẽ không tìm sang font màu nữa.

**Font thật của bạn luôn thắng.** Bạn thêm Arial thật thì bản thay thế của Wine GUI nhường chỗ, bỏ ra thì bản thay thế quay lại.

**Wine tự gỡ Tahoma khỏi danh sách font** khi thấy bản của nó bị thay. Mà thiếu Tahoma thì mọi app Electron tắt ngay khi mở. `fix.py` xoá
ghi chú khiến Wine làm vậy.

## Thư viện của Wine (`patches/`, `data/dlls/`)

| Bản vá | Sửa |
| --- | --- |
| `wine-gdi32-emoji` | GDI tra từng nửa ký tự nên không vẽ được emoji. Emoji ghép (gia đình, nghề nghiệp) bị xoá trắng. Dấu tiếng Việt tách rời của app cũ dùng bảng mã 1258. Dòng chữ bị cắt đầu trong ô nhập nhiều dòng. Chữ "ư" của `.VnTime` biến mất trong ô nhập. |
| `wine-gdiplus-emoji` | Như trên, cho ứng dụng .NET. |
| `wine-riched20-fallback` | Ô soạn thảo giàu định dạng (khung chat, trang giấy phép) không mượn chữ từ font khác. |
| `wine-dwrite-fallback` | Bảng dò font của DirectWrite không có mục cho chữ Việt, ký hiệu và emoji. |
| `wine-d2d1-nocolor` | Chữ biến mất khi font có màu nhưng đoạn chữ thì không. |

Các bản vá áp được cho Wine 11.0 và 12.0-rc3. Chúng viết theo cách của Wine nên có thể gửi về dự án gốc.

Wine đã cài trên máy không bị sửa gì. `winegui/runtime.py` tạo trong `~/.local/share/wine-gui/wine` một thư mục toàn liên kết tới Wine đó
(khoảng 2 MB cộng 5 thư viện đã vá), rồi chạy ứng dụng từ đấy.

## Phần mềm Việt trước thời Unicode

Phần mềm kế toán, thuế, sổ sách đời cũ gửi chữ dưới dạng byte và trông vào font có bảng chữ riêng. Không có đúng font thì "Phiếu thu tiền
mặt" hiện thành "PhiÕu thu tiÒn mÆt".

![Trên: trước khi vá. Dưới: sau khi vá](images/chu-cu.png)

- **Font thay thế** cho `.VnTime`, `.VnTimeH`, `.VnArial`, `.VnArialH`, `.VnCourier New` (bảng mã TCVN3) và `VNI-Times`, `VNI-Helve` (bảng mã VNI). `fonts/build_fonts.py old` dựng chúng từ Liberation, chỉ xếp lại chữ. Hai bảng mã được so từng chữ với UniKey và glibc. Các font cùng họ như `.VnTahoma`, `.VnAvant`, `VNI-Avo` dùng chung các bản này, nên đúng chữ nhưng kiểu chữ không giống hệt bản gốc.
- **Wine bỏ qua mọi font có tên bắt đầu bằng dấu chấm**, kể cả `.VnTime` gốc. Vì vậy font được đặt tên không có dấu chấm, rồi khai báo thay cho tên cũ. Font `.Vn…` do người dùng thêm cũng được xử lý như vậy.
- **Chữ "ư" của TCVN3 nằm ở mã của dấu gạch nối mềm**, thứ mà Uniscribe trong Wine luôn giấu đi. Bản vá `wine-gdi32-emoji` cho nó hiện lại.

- **Gõ vào các phần mềm này** cần Windows phương Tây, như đa số máy ở Việt Nam hồi đó. Với bảng mã tiếng Việt 1258, 12 chữ TCVN3 (è é ề ế í ị ó…) và 13 chữ VNI gõ vào thành dấu hỏi. Ngôn ngữ *Tiếng Việt cũ* đặt `LC_CTYPE` và `LC_MESSAGES` về tiếng Anh, còn ngày và số vẫn viết theo máy. App tự chọn nó khi thấy tên các font trên trong tệp chương trình. Bộ gõ phải xuất đúng bảng mã: trong Ngó Sen là mục *Bảng mã*.

Một điểm nhỏ: `VNI` coi dấu là một ký tự riêng, đè lên chữ đứng trước. Vị trí dấu được tính theo độ rộng trung bình của các nguyên âm,
nên ở chữ hẹp hoặc rộng nó có thể lệch một chút.

## Gõ tiếng Việt (`ime/winegui-ime.c`)

Bộ gõ không gạch chân như Ngó Sen làm việc thế này: nó bấm Xoá lùi để xoá chữ vừa gõ, rồi gửi lại chữ đã có dấu. Trong Wine, hễ ứng dụng
hơi bận là hỏng, vì hai lỗi:

1. **libX11 đảo thứ tự.** Mọi phím và chữ bộ gõ trả về được đặt lên *đầu* hàng đợi, và nó chỉ nhớ được một cái. Hai cái đến sát nhau sẽ ra ngược, cái bị quên còn đi qua bộ gõ lần nữa.
2. **Wine cho chữ vượt phím.** Chữ của bộ gõ đi đường tin nhắn, phím đi đường phần cứng, mà ứng dụng luôn nhận tin nhắn trước. Chữ mới chen vào trước phím Xoá lùi rồi bị chính phím đó xoá.

Bản sửa là một thư viện nhỏ được nạp cùng Wine. Nó xếp lại đúng thứ tự, và gõ chữ như gõ phím Unicode, đúng cách UniKey làm trên Windows.

Kiểu gõ có gạch chân hiện ngay trong ô nhập (IBus, hoặc fcitx5 khi bật *Use On The Spot*) vẫn đi đường cũ của Wine. Ở kiểu này thư viện giữ phím mới lại cho tới khi ứng dụng nhận xong phím cũ, rồi gọi Wine quay lại lấy. Wine 11 có thể ngủ quên khi có sự kiện đến đúng lúc nó đang vẽ, nên lời gọi được nhắc lại mỗi 10 ms.

Các số dưới đây được ghi lại trong lúc phát triển.

Để đo, `tests/typing/run.py` bấm phím thật qua fcitx5 vào một ứng dụng Windows rồi so lại chữ, với một câu 30 từ. Bảng là số từ sai trong
một lần chạy (Wine gốc thì mỗi lần ra một con số khác):

| Trường hợp (Ngó Sen, chế độ Gõ Sen) | Wine 11.0 | Có bản sửa |
| --- | --- | --- |
| Phiên X11, ứng dụng rảnh | 14 từ sai | 0 |
| Phiên X11, ứng dụng bận | 14 | 0 |
| Phiên Wayland, ứng dụng bận | 22 | 0 |
| Phiên Wayland, gõ rất nhanh | 30 | 0 |
| Ô soạn thảo giàu định dạng | 30 | 0 |
| Ứng dụng 32-bit | 10 | 0 |
| Phần mềm dùng `.VnTime`, bảng mã TCVN3 | 21 | 0 |
| Phần mềm dùng `VNI-Times`, bảng mã VNI | 30 | 0 |

Muốn tự so sánh, bạn tắt bản sửa bằng `WINEGUI_IME=0`. Muốn xem nó đang làm gì, đặt `WINEGUI_IME=debug`.
