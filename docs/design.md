# Thiết kế

**Tiếng Việt** · [English](en/design.md)

Tài liệu này dành cho bạn nào muốn đọc hay sửa mã: phần nào nằm ở đâu, và vì sao làm như vậy.

## Các phần

| Nơi | Việc |
| --- | --- |
| `winegui/library.py` | Danh sách ứng dụng, mỗi ứng dụng một thư mục trong `~/.local/share/wine-gui/apps` |
| `winegui/environment.py` | Tạo môi trường, dùng chung thư viện của Wine, cập nhật khi Wine đổi |
| `winegui/setup.py` | Chạy bộ cài, tìm ứng dụng vừa cài |
| `winegui/fix.py` | Áp font và registry vào một môi trường |
| `winegui/runtime.py` | Bản nhìn riêng của Wine có 5 thư viện chữ đã vá |
| `winegui/launchers.py` | Mở ứng dụng, tạo mục trong menu của Ubuntu |
| `winegui/needs.py` | Tìm thư viện mà ứng dụng cần nhưng môi trường chưa có |
| `winegui/components.py` | Các thư viện cài sẵn bằng một nút: .NET, Visual C++, Visual Basic 6, DXVK… |
| `winegui/extras.py` | Font và DLL do người dùng đưa vào |
| `winegui/system.py` | Trang kiểm tra máy |
| `winegui/pe.py`, `lnk.py`, `icons.py`, `registry.py` | Đọc tệp của Windows |
| `winegui/ui/` | Giao diện GTK4, libadwaita |
| `packaging/wine-gui-setup` | Phần duy nhất chạy bằng quyền quản trị, chỉ nhận ba lệnh cố định |

## Lựa chọn chính

**Không đụng vào hệ thống.** Bản vá nằm trong thư mục người dùng và chỉ dùng khi Wine đúng phiên bản. Wine được nâng cấp thì ứng dụng vẫn
chạy, chỉ mất phần vá trong thư viện.

**Không ghi đè đồ thật.** Font thật của Microsoft, dù do app hay người dùng cài, luôn được giữ.

**Chương trình dòng lệnh chạy trong cửa sổ của Wine** (`wineconsole`), để không phụ thuộc terminal của từng máy. `launchers.py` nhận ra
chúng nhờ trường Subsystem trong tệp `.exe`, rồi chạy qua `data/console.cmd`. Tên, đường dẫn và tham số được truyền bằng biến môi trường,
vì `cmd` hiểu nhầm dấu ngoặc và `&` trên dòng lệnh.

**Có vài cái tên mà phần mềm khác đang dựa vào,** ví dụ tường lửa hỏi theo từng ứng dụng: thư mục
`~/.local/share/wine-gui/apps/<id>/prefix` và `~/.local/share/wine-gui/wine/<mã>`, trường `name` trong `app.json`, `Name` và `Icon` trong
`wine-gui-<id>.desktop`. Không cần thiết thì đừng đổi.

**Chương trình bị sập thì đóng ngay,** không hiện hộp thoại báo lỗi của Wine. Hộp thoại đó giữ chương trình lại tới khi có người bấm
*Close*, nên Zalo không mở lại được `ZaloCall.exe` của nó. Nhật ký chỉ còn một dòng có địa chỉ lỗi. Khi cần chi tiết để tìm lỗi, bạn đặt
`ShowCrashDialog` thành 1 trong `HKCU\Software\Wine\WineDbg`, Wine GUI sẽ giữ nguyên.

**Mất mạng không có nghĩa là "không có".** `wine-gui-setup` chỉ dùng Wine của hệ thống khi WineHQ trả lời 404. Không tới được máy chủ thì
nó thử lại hai phút rưỡi, đủ để một tường lửa tự chặn khi không ai trả lời kịp hỏi lại lần nữa, rồi thoát với mã 75 để giao diện biết là
do mạng.

**Ngôn ngữ mặc định là tiếng Việt** cho app không dùng Unicode, còn cách viết số và ngày thì theo máy.

## Thư viện còn thiếu

`needs.py` lo việc này, và nó tìm vào ba lúc:

1. **Sau khi cài.** Đọc bảng nhập của tệp `.exe` và các DLL đi cùng, so với thư viện đang có. Với Visual Basic 6 thì tìm thêm tên tệp `.ocx` trong chương trình, vì nó chỉ nạp chúng lúc chạy. Với .NET từ bản 3 trở đi thì đọc `runtimeconfig.json`.
2. **Khi bộ cài báo lỗi.** Wine ghi lại thư viện nào không nạp được. App giải thích trong cửa sổ của mình, thêm thư viện rồi mở lại bộ cài một lần. Nếu người dùng đã bảo bộ cài bỏ qua lỗi, các tệp `.ocx` hỏng được đăng ký sau.
3. **Khi ứng dụng tắt ngay sau khi mở.** Cũng dựa vào nhật ký, và đọc lại tệp như bước 1.

Nơi lấy thư viện:

- .NET 6 trở đi: danh sách phát hành chính thức của Microsoft, kiểm tra SHA-512, luôn là bản vá mới nhất.
- Visual Basic 6: bản SP6 qua winetricks (archive.org). Nếu không vào được thì lấy bản đầu tiên còn trên máy chủ của Microsoft. Bộ điều khiển `.ocx` lấy từ gói cập nhật của Microsoft.
- .NET Framework 3.5 và 4.8: winetricks. Sau đó trả lại phiên bản Windows đã chọn và tắt dịch vụ biên dịch ngầm, vì nó chạy nhiều phút sau mỗi lần mở.
- Còn lại: winetricks đi kèm.

Có một chỗ phải để ý: bộ cài của Microsoft cần ghi đè một số thư viện của Wine, trong khi môi trường gọn chỉ chứa liên kết tới tệp của
hệ thống. Vì vậy `environment.make_replaceable()` đổi các liên kết đó thành bản sao trước khi cài, và môi trường chỉ được thu gọn sau
bước cuối cùng.

DLL của người dùng được chép vào thư mục 32-bit hoặc 64-bit cho đúng loại. Chỉ khi Wine có sẵn bản của nó mới cần khai báo ưu tiên. Các DLL lõi như `kernel32`, `user32` bị từ chối, vì thay chúng thì không ứng dụng nào chạy được nữa.

## Khi có Wine mới

```bash
patches/build.sh 12.0                       # cần gcc-mingw-w64, flex, bison
# sửa dòng WINE= trong packaging/wine-gui-setup thành 12.0
python3 -m pytest                           # kiểm tra hai chỗ trên khớp nhau
tests/typing/run.py                         # gõ thật qua fcitx5
packaging/build-deb.sh
```

## Phát hành

Mỗi khi `main` thay đổi, GitHub Actions ([build.yml](../.github/workflows/build.yml)) dựng gói `.deb`, cài thử và chạy phần thử. Gói nằm
trong mục *Artifacts* của lượt chạy, GitHub giữ 90 ngày. Khi tài khoản hết dung lượng artifact thì mục này trống, nhưng phát hành vẫn
bình thường vì gói được lấy từ bộ nhớ đệm của lượt chạy.

Nếu phiên bản trong mã nguồn chưa có thẻ, CI tự gắn thẻ vào đúng commit đó và tạo trang phát hành kèm tệp `.deb`. Vậy để ra bản mới, ví dụ 1.0.1, chỉ cần đẩy lên `main` ba chỗ sửa:

- `__version__` trong `winegui/__init__.py`;
- `<release>` trong `packaging/io.github.LongCX.WineGui.metainfo.xml`;
- mục `## 1.0.1` ở đầu `CHANGELOG.md`. Đây cũng là nội dung trang phát hành.

Thiếu một chỗ thì phần thử báo lỗi và không có gì được phát hành.

## Kiểm thử

- `python3 -m pytest`: phần lõi, vài giây.
- `tests/typing/run.py`: gõ thật qua bộ gõ, vài phút. Thêm `--without-fix` để thấy lỗi của Wine.
- `tests/winprobe/langprobe.cpp`: đo ký tự bị thiếu.
- `tools/fontcheck.cpp`: cửa sổ mẫu, mở từ menu *Xem thử chữ*.
