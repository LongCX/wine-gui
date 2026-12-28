"""The interface is in English, or in Vietnamese when that is the language of the desktop. English texts are the keys."""
import os


def _language():
    """The language of messages, looked up in the order that gettext uses."""
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        if value := os.environ.get(name):
            return value
    return "en"


VIETNAMESE = _language().startswith("vi")


def tr(text):
    return VI.get(text, text) if VIETNAMESE else text


VI = {
    "View":
        "Xem",
    "Done":
        "Xong",
    "App not found":
        "Không tìm thấy ứng dụng",
    "It may have been removed. Open Wine GUI to see the list.":
        "Nó có thể đã bị gỡ. Mở Wine GUI để xem danh sách.",
    "Could not open {0}":
        "Không mở được {0}",
    "{0} is missing {1}":
        "{0} còn thiếu {1}",
    "Open Wine GUI, pick the app and go to Libraries and fonts.":
        "Mở Wine GUI, chọn ứng dụng rồi vào Thư viện và font.",
    "{0} closed unexpectedly":
        "{0} vừa đóng bất thường",
    "Open Wine GUI, pick the app and read its log.":
        "Mở Wine GUI, chọn ứng dụng rồi xem Nhật ký.",
    "{0} is not a Wine environment (drive_c or system.reg is missing).":
        "{0} không phải môi trường Wine (thiếu drive_c hoặc system.reg).",
    "Close every Windows program in this environment first.":
        "Hãy đóng mọi ứng dụng Windows trong môi trường này trước.",
    "Added {0} fonts and the language settings to {1}.":
        "Đã thêm {0} font và cài đặt ngôn ngữ vào {1}.",
    "Install and run Windows programs and games on Linux.":
        "Cài và chạy ứng dụng, game Windows trên Linux.",
    "Commands: run ID [NUMBER] opens an installed app, list shows them, fix FOLDER adds the language fix to an existing Wine environment.":
        "Các lệnh: run ID [SỐ] mở một ứng dụng đã cài, list liệt kê chúng, fix THƯ_MỤC vá ngôn ngữ cho môi trường Wine có sẵn.",
    "FILE or COMMAND":
        "TỆP hoặc LỆNH",
    "For most .NET programs, small and quick to install":
        "Cho đa số ứng dụng .NET, nhẹ và cài nhanh",
    "Microsoft's own, for when Wine Mono is not enough. Takes a few minutes":
        "Bản của Microsoft, khi Wine Mono chưa đủ. Cài vài phút",
    "Microsoft's own, for .NET 2.0 to 3.5 programs. Takes a few minutes":
        "Bản của Microsoft cho ứng dụng .NET 2.0 đến 3.5. Cài vài phút",
    "For recent .NET programs":
        "Cho ứng dụng .NET mới",
    "For programs that report .NET 9 missing":
        "Cho ứng dụng báo thiếu .NET 9",
    "For programs that report .NET 8 missing":
        "Cho ứng dụng báo thiếu .NET 8",
    "For programs that report .NET 6 missing":
        "Cho ứng dụng báo thiếu .NET 6",
    "Needed by a great many programs and games":
        "Rất nhiều ứng dụng và game cần",
    "For programs that report mfc120 or msvcr120 missing":
        "Cho ứng dụng báo thiếu mfc120, msvcr120",
    "For programs that report mfc110 or msvcr110 missing":
        "Cho ứng dụng báo thiếu mfc110, msvcr110",
    "For programs that report mfc100 or msvcr100 missing":
        "Cho ứng dụng báo thiếu mfc100, msvcr100",
    "For programs that report mfc90 or msvcr90 missing":
        "Cho ứng dụng báo thiếu mfc90, msvcr90",
    "For programs that report mfc80 or msvcr80 missing":
        "Cho ứng dụng báo thiếu mfc80, msvcr80",
    "For programs that report mfc71 missing":
        "Cho ứng dụng báo thiếu mfc71",
    "For programs that report mfc42 missing":
        "Cho ứng dụng báo thiếu mfc42",
    "For programs that report msvbvm60 missing":
        "Cho ứng dụng báo thiếu msvbvm60",
    "Visual Basic 6 controls":
        "Bộ điều khiển Visual Basic 6",
    "For programs that report an .ocx file missing, such as MSCOMCTL.OCX or MSWINSCK.OCX":
        "Cho ứng dụng báo thiếu tệp .ocx, như MSCOMCTL.OCX, MSWINSCK.OCX",
    "DirectX 8 to 11 on top of Vulkan, for smoother games":
        "DirectX 8 đến 11 chạy bằng Vulkan, giúp game mượt hơn",
    "DirectX 12 on top of Vulkan":
        "DirectX 12 chạy bằng Vulkan",
    "Extra DirectX 9 to 11 libraries":
        "DirectX 9 đến 11 bổ sung",
    "For games that report d3dx9, d3dx10, d3dx11 or d3dcompiler_43 missing":
        "Cho game báo thiếu d3dx9, d3dx10, d3dx11 hay d3dcompiler_43",
    "DirectX shader compiler":
        "Trình biên dịch DirectX",
    "For games that report d3dcompiler_47 missing":
        "Cho game báo thiếu d3dcompiler_47",
    "Sound for games that report OpenAL32 missing":
        "Âm thanh cho game báo thiếu OpenAL32",
    "For games that report PhysXLoader missing":
        "Cho game báo thiếu PhysXLoader",
    "MSXML 3 and 6":
        "MSXML 3 và 6",
    "For programs that fail while reading XML files":
        "Cho ứng dụng báo lỗi khi đọc tệp XML",
    "Microsoft core fonts":
        "Font gốc của Microsoft",
    "The genuine Arial, Times New Roman, Verdana, Georgia…":
        "Arial, Times New Roman, Verdana, Georgia… bản thật",
    "Genuine Tahoma":
        "Font Tahoma gốc",
    "The genuine font from Microsoft":
        "Bản thật của Microsoft",
    "Genuine Office fonts":
        "Font Office gốc",
    "The genuine Calibri, Cambria, Candara, Consolas, Constantia, Corbel":
        "Calibri, Cambria, Candara, Consolas, Constantia, Corbel bản thật",
    "Visual C++ and Visual Basic":
        "Visual C++ và Visual Basic",
    "Other":
        "Khác",
    "Microsoft fonts":
        "Font của Microsoft",
    "Installing {0}…":
        "Đang cài {0}…",
    "Downloading {0}… {1}%":
        "Đang tải {0}… {1}%",
    "Could not install {0}. Check the network and try again, or see the app's installation log.":
        "Chưa cài được {0}. Kiểm tra mạng rồi thử lại, hoặc xem Nhật ký cài đặt của ứng dụng.",
    "{0} is a 32-bit program, and this computer has no 32-bit Vulkan yet, so DXVK cannot work. Open System check and press Install next to Graphics for games.":
        "{0} là ứng dụng 32-bit, mà máy chưa có Vulkan 32-bit nên DXVK chưa dùng được. Hãy vào Kiểm tra máy và bấm Cài ở mục Đồ hoạ cho game.",
    "Could not read which Wine Mono version this Wine needs.":
        "Không đọc được phiên bản Wine Mono mà Wine cần.",
    "Installing Wine Mono…":
        "Đang cài Wine Mono…",
    "Could not install Wine Mono.":
        "Không cài được Wine Mono.",
    "Looking for the latest {0}…":
        "Đang tìm bản {0} mới nhất…",
    "Could not read Microsoft's list of {0} releases. Check the network and try again. ({1})":
        "Không đọc được danh sách {0} của Microsoft. Kiểm tra mạng rồi thử lại. ({1})",
    "Could not install {0}. See the app's installation log.":
        "Không cài được {0}. Xem Nhật ký cài đặt của ứng dụng.",
    "Could not unpack {0}. See the app's installation log.":
        "Không giải nén được {0}. Xem Nhật ký cài đặt của ứng dụng.",
    "The downloaded {0} file is damaged. Please try again.":
        "Tệp {0} tải về bị hỏng. Hãy thử lại.",
    "Downloading {0}…":
        "Đang tải {0}…",
    "Could not download {0}. Check the network and try again. ({1})":
        "Không tải được {0}. Kiểm tra mạng rồi thử lại. ({1})",
    "Wine could not create a new environment. ":
        "Wine không tạo được môi trường mới. ",
    "Not TrueType or OpenType font files: {0}":
        "Không phải tệp font TrueType hay OpenType: {0}",
    "“{0}” is not a .dll or .ocx file that Windows can use.":
        "“{0}” không phải tệp .dll hay .ocx mà Windows dùng được.",
    "“{0}” is a core part of Windows. With another copy in place of Wine's own, no program would start any more.":
        "“{0}” là phần lõi của Windows. Thay bản của Wine bằng bản khác thì không ứng dụng nào mở được nữa.",
    "“{0}” is a .NET library, which only works next to the program. Copy it into the program's folder.":
        "“{0}” là thư viện .NET, chỉ có tác dụng khi nằm cạnh ứng dụng. Hãy chép nó vào thư mục chứa ứng dụng.",
    "{0} cannot register itself with Windows. It may need other libraries.":
        "{0} không tự đăng ký được với Windows. Có thể nó còn cần thư viện khác.",
    "{0} is a {1}-bit library, but {2} is a {3}-bit program and cannot use it.":
        "{0} là thư viện {1}-bit, còn {2} là ứng dụng {3}-bit nên không dùng được nó.",
    "The program has ended. You can type further commands, or close this window.":
        "Chương trình đã kết thúc. Bạn có thể gõ lệnh tiếp, hoặc đóng cửa sổ này.",
    "Still missing: {0}. Close the app, then install from its Libraries and fonts page.":
        "Còn thiếu {0}. Hãy đóng ứng dụng rồi cài trong trang Thư viện và font của nó.",
    "The installer stopped because {0} was missing. It has been added; start over in its window":
        "Bộ cài dừng lại vì thiếu {0}. Đã thêm rồi, hãy làm lại từ đầu trong cửa sổ của nó",
    "The installer reports that {0} is missing. Just close it; Wine GUI will add {1} and open the installer again":
        "Bộ cài báo lỗi vì thiếu {0}. Cứ đóng nó lại, Wine GUI sẽ thêm {1} rồi mở lại bộ cài",
    "Wine GUI was not given administrator rights. You can run this command in a terminal yourself and then open System check again:\n\n{0}":
        "Máy không cấp quyền quản trị cho Wine GUI. Bạn có thể tự chạy lệnh này trong Terminal, rồi mở lại trang Kiểm tra máy:\n\n{0}",
    "Wine is needed to run Windows programs":
        "Cần cài Wine để chạy ứng dụng Windows",
    "Install Wine":
        "Cài Wine",
    "{0}, matching the text patches":
        "{0}, khớp với bản vá chữ",
    "{0} is old. {1} is more stable and shows emoji everywhere":
        "{0} đã cũ. {1} ổn định hơn và hiện được emoji ở mọi nơi",
    "Upgrade":
        "Nâng cấp",
    "{0} is not the version the bundled patches need ({1}). Vietnamese is complete, but emoji and some Korean, Japanese and Chinese text may show as boxes":
        "{0} khác bản mà bản vá đi kèm cần ({1}). Tiếng Việt vẫn đủ, nhưng emoji và chữ Hàn, Nhật, Trung ở vài chỗ có thể là ô vuông",
    "32-bit programs":
        "Ứng dụng 32-bit",
    "Ready":
        "Chạy được",
    "The 32-bit part of Wine is missing; many installers will not open":
        "Thiếu phần 32-bit của Wine, nhiều bộ cài sẽ không mở được",
    "Install":
        "Cài",
    "Korean, Japanese and Chinese text":
        "Chữ Hàn, Nhật, Trung",
    "Noto CJK fonts are present":
        "Có font Noto CJK",
    "Noto CJK fonts are missing; this text will show as boxes":
        "Thiếu font Noto CJK, chữ Hàn, Nhật, Trung sẽ là ô vuông",
    "Install fonts":
        "Cài font",
    "Vietnamese input":
        "Gõ tiếng Việt",
    "Neither fcitx5 nor IBus is running":
        "Không thấy fcitx5 hay IBus đang chạy",
    "Using {0}, with the fix for lost and jumping letters":
        "Dùng {0}, đã bật bản sửa mất chữ và nhảy chữ",
    "Using {0}, but the fix for lost letters is missing. Reinstall Wine GUI":
        "Dùng {0}, nhưng thiếu bản sửa mất chữ. Hãy cài lại Wine GUI",
    "The Vulkan driver is missing; DirectX games will be slow or will not run":
        "Thiếu trình điều khiển Vulkan, game DirectX sẽ chậm hoặc không chạy",
    "64-bit Vulkan is present; the 32-bit one for older games is missing":
        "Có Vulkan 64-bit, thiếu bản 32-bit cho game cũ",
    "64-bit and 32-bit Vulkan are present":
        "Có Vulkan 64-bit và 32-bit",
    "No graphics card found. 3D games will be very slow":
        "Không thấy card đồ hoạ. Game 3D sẽ rất chậm",
    "Graphics for games":
        "Đồ hoạ cho game",
    "Could not download from {0}. The network may be unstable, or a firewall is blocking it.":
        "Không tải được từ {0}. Có thể mạng đang chập chờn, hoặc tường lửa đang chặn.",
    "The system installer failed part-way. Details shows why.":
        "Trình cài đặt của hệ thống báo lỗi giữa chừng. Phần Chi tiết ghi lý do.",
    "Close app":
        "Đóng ứng dụng",
    "Open":
        "Mở",
    "Companion programs":
        "Ứng dụng đi kèm",
    "Open {0}":
        "Mở {0}",
    "How it runs":
        "Cách chạy",
    "Takes effect the next time it is opened.":
        "Có tác dụng từ lần mở tiếp theo.",
    "Scale":
        "Độ phóng to",
    "When text in the app is too small":
        "Khi chữ trong ứng dụng quá nhỏ",
    "Language for old programs":
        "Ngôn ngữ cho ứng dụng cũ",
    "Programs without Unicode":
        "Ứng dụng không dùng Unicode",
    "Pretend to be":
        "Giả làm",
    "Show in the app menu":
        "Có trong menu ứng dụng",
    "Open it from there like any other app":
        "Mở được từ đó như ứng dụng thường",
    "When typing, switch your input method's character set to TCVN3 or VNI":
        "Khi gõ, hãy đổi bảng mã của bộ gõ sang TCVN3 hoặc VNI",
    "Will apply once {0} is closed":
        "Sẽ áp dụng khi {0} được đóng",
    "Could not change it":
        "Chưa đổi được",
    "Libraries and fonts":
        "Thư viện và font",
    "Added: {0}":
        "Đã thêm {0}",
    ".NET, Visual C++, DLLs, fonts… for programs that report them missing":
        ".NET, Visual C++, DLL, font… cho ứng dụng báo thiếu",
    "Tools":
        "Công cụ",
    "Run another file in this environment…":
        "Chạy tệp khác trong môi trường này…",
    "Updates, add-ons, input methods…":
        "Bản cập nhật, phần mở rộng, bộ gõ…",
    "Open the C: drive":
        "Mở ổ C:",
    "See the app's files":
        "Xem tệp của ứng dụng",
    "Wine settings":
        "Cài đặt Wine",
    "winecfg, for experienced users":
        "winecfg, cho người rành",
    "Reapply the language fix":
        "Áp lại bản vá ngôn ngữ",
    "When an installer has overwritten fonts":
        "Khi một bộ cài đã ghi đè font",
    "Log":
        "Nhật ký",
    "The last run":
        "Lần chạy gần nhất",
    "Log of the last run":
        "Nhật ký lần chạy gần nhất",
    "Installation log":
        "Nhật ký cài đặt",
    "Installer and components":
        "Bộ cài và thành phần",
    "Could not open it":
        "Không mở được",
    "{0} is running":
        "{0} đang chạy",
    "Close the app and try again.":
        "Hãy đóng ứng dụng rồi thử lại.",
    "Could not apply the fix":
        "Chưa vá được",
    "Language fix reapplied":
        "Đã áp lại bản vá ngôn ngữ",
    "Remove {0}":
        "Bỏ {0}",
    "Remove {0}?":
        "Bỏ {0}?",
    "The app and all data inside its environment will be deleted. Files in your Documents and Downloads are kept.":
        "Ứng dụng và mọi dữ liệu nằm trong môi trường của nó sẽ bị xoá. Tệp trong Tài liệu và Tải về của bạn vẫn còn.",
    "Remove":
        "Bỏ",
    "System check":
        "Kiểm tra máy",
    "Check failed":
        "Không kiểm tra được",
    "No administrator rights":
        "Chưa có quyền quản trị",
    "Copy command":
        "Chép lệnh",
    " Check it, then press {0} again.":
        " Hãy kiểm tra rồi bấm {0} lại.",
    "Could not install {0}":
        "Chưa cài được {0}",
    "Installing…":
        "Đang cài…",
    "Choose a Windows installer or program":
        "Chọn tệp cài đặt hoặc ứng dụng Windows",
    "Windows programs (.exe, .msi)":
        "Ứng dụng Windows (.exe, .msi)",
    "Cancel":
        "Huỷ",
    "Details":
        "Chi tiết",
    "Close":
        "Đóng",
    "Automatic (Vietnamese)":
        "Tự động (tiếng Việt)",
    "Old Vietnamese (.VnTime, VNI)":
        "Tiếng Việt cũ (.VnTime, VNI)",
    "Application":
        "Ứng dụng",
    "Creating its own environment":
        "Tạo môi trường riêng",
    "Adding Vietnamese, Korean, Japanese, Chinese and emoji":
        "Thêm tiếng Việt, Hàn, Nhật, Trung và emoji",
    "Installing the chosen components":
        "Cài thành phần cần thêm",
    "Running the installer":
        "Chạy bộ cài",
    "Finding what was installed":
        "Tìm ứng dụng vừa cài",
    "Adding missing libraries":
        "Thêm thư viện còn thiếu",
    "Install app":
        "Cài ứng dụng",
    "Name":
        "Tên",
    "Type":
        "Loại",
    "This is an installer":
        "Đây là bộ cài",
    "More options":
        "Tuỳ chọn thêm",
    "Only needed if the app does not behave as expected":
        "Chỉ cần khi ứng dụng không chạy như ý",
    "Programs without Unicode, such as old Japanese games":
        "Ứng dụng không dùng Unicode, như game Nhật đời cũ",
    "Libraries and fonts to preinstall":
        "Thư viện và font cài sẵn",
    "Wine GUI adds whatever the program lacks. Choose here only if the installer demands something first":
        "Wine GUI tự thêm những gì ứng dụng thiếu. Chỉ cần chọn khi bộ cài đòi có trước",
    "Add app":
        "Thêm ứng dụng",
    "This file runs as it is, without installing. After adding it, do not delete or move it.":
        "Tệp này chạy thẳng, không cần cài. Sau khi thêm, đừng xoá hay di chuyển nó.",
    "Installing {0}":
        "Đang cài {0}",
    "Installation finished":
        "Đã cài xong",
    "The installer is still running, or has opened the program itself. When it is done, press “Installation finished”":
        "Bộ cài vẫn chạy, hoặc đã tự mở ứng dụng. Khi cài xong, bấm “Đã cài xong”",
    "Follow the instructions in the {0} window":
        "Làm theo hướng dẫn trong cửa sổ của {0}",
    "Could not install":
        "Chưa cài được",
    "Choose the apps to add":
        "Chọn ứng dụng muốn thêm",
    "The installer added {0} programs.":
        "Bộ cài vừa thêm {0} ứng dụng.",
    "Add":
        "Thêm",
    "No installed program found yet":
        "Chưa thấy ứng dụng nào được cài",
    "If the installer has finished, point to the program's .exe file. If you cancelled it, discard this installation.":
        "Nếu bộ cài đã chạy xong, hãy chỉ ra tệp .exe của ứng dụng. Nếu bạn đã huỷ nó, hãy bỏ lần cài này.",
    "Discard this installation":
        "Bỏ lần cài này",
    "Choose .exe file…":
        "Chọn tệp .exe…",
    "Choose the program's .exe file":
        "Chọn tệp .exe của ứng dụng",
    "The app is also in the app menu.":
        "Ứng dụng cũng có trong menu ứng dụng.",
    "\n\nThis program uses the {0} character set, from before Unicode. To type Vietnamese into it, switch your input method to {1}.":
        "\n\nỨng dụng này viết theo bảng mã {0}, có trước Unicode. Khi gõ tiếng Việt vào nó, hãy đổi bảng mã của bộ gõ sang {1}.",
    "{0} is ready":
        "{0} đã sẵn sàng",
    "You can install them again from the app's page.":
        "Bạn có thể cài lại chúng trong trang của ứng dụng.",
    "Some components are missing":
        "Còn thiếu vài thành phần",
    "Missing":
        "Còn thiếu",
    "Based on the program's files and its last run.":
        "Dựa vào tệp của ứng dụng và lần chạy gần nhất.",
    "Yours":
        "Của bạn",
    "Files you already have that the program needs.":
        "Tệp bạn có sẵn mà ứng dụng cần.",
    "This app needs":
        "Ứng dụng này cần",
    "Installed":
        "Đã cài",
    "Waiting…":
        "Đang chờ…",
    "Close the app before installing libraries.":
        "Hãy đóng ứng dụng rồi cài thư viện.",
    "32-bit Vulkan is missing":
        "Còn thiếu Vulkan 32-bit",
    "Wine GUI does not ship this one. If you have the file, press Add DLL":
        "Không có sẵn trong Wine GUI. Nếu bạn có tệp này, hãy bấm Thêm DLL",
    "Add font…":
        "Thêm font…",
    ".ttf, .otf or .ttc files":
        "Tệp .ttf, .otf hoặc .ttc",
    "Add DLL…":
        "Thêm DLL…",
    ".dll or .ocx files, 32-bit or 64-bit":
        "Tệp .dll hoặc .ocx, 32-bit hay 64-bit đều được",
    "Library ":
        "Thư viện ",
    " and ":
        " và ",
    "{0} will no longer be able to use it. Your original file is kept.":
        "{0} sẽ không dùng được nó nữa. Tệp gốc của bạn vẫn còn.",
    "Removed {0}":
        "Đã bỏ {0}",
    "Choose fonts":
        "Chọn font",
    "Added {0}":
        "Đã thêm {0}",
    "Choose libraries":
        "Chọn thư viện",
    "Windows libraries (.dll, .ocx)":
        "Thư viện Windows (.dll, .ocx)",
    "Added, but note":
        "Đã thêm, nhưng cần lưu ý",
    "Text preview":
        "Xem thử chữ",
    "Fix an existing Wine environment…":
        "Vá môi trường Wine có sẵn…",
    "About Wine GUI":
        "Giới thiệu Wine GUI",
    "Drop an .exe or .msi file here":
        "Thả tệp .exe hoặc .msi vào đây",
    "Every app gets its own environment, with Vietnamese, Korean, Japanese, Chinese and emoji ready.":
        "Mỗi ứng dụng có môi trường riêng, có sẵn tiếng Việt, Hàn, Nhật, Trung và emoji.",
    "Choose file…":
        "Chọn tệp…",
    "Running":
        "Đang chạy",
    "Close {0}":
        "Đóng {0}",
    "Wine is not installed":
        "Chưa có Wine",
    "Install Wine before adding Windows programs.":
        "Cần cài Wine trước khi thêm ứng dụng Windows.",
    "Open System check":
        "Mở trang kiểm tra",
    "Not a Windows program":
        "Không phải ứng dụng Windows",
    "“{0}” is not an .exe or .msi file that Windows can run. If it is an archive, extract it first.":
        "“{0}” không phải tệp .exe hay .msi mà Windows chạy được. Nếu đó là tệp nén, hãy giải nén trước.",
    "Could not open the file":
        "Không mở được tệp",
    "Stop installing {0}?":
        "Dừng cài {0}?",
    "This installation is not finished. If you close Wine GUI, what has been installed is deleted.":
        "Lần cài này chưa xong. Nếu đóng Wine GUI, những gì đã cài sẽ bị xoá.",
    "Stop and close":
        "Dừng và đóng",
    "Opening {0}…":
        "Đang mở {0}…",
    "Missing libraries":
        "Còn thiếu thư viện",
    "{0} needs {1} to run.":
        "{0} cần {1} để chạy.",
    "Install and reopen":
        "Cài và mở lại",
    "{0} needs {1}. Wine GUI does not ship it, but you can add it if you have the file.":
        "{0} cần {1}. Wine GUI không có sẵn, nhưng bạn có thể thêm nếu có tệp này.",
    "Add DLL":
        "Thêm DLL",
    "The program closed right after starting (code {0}). The log may say why.":
        "Ứng dụng tự đóng ngay sau khi mở (mã {0}). Nhật ký có thể cho biết vì sao.",
    "View log":
        "Xem nhật ký",
    "Close {0}?":
        "Đóng {0}?",
    "Anything not saved in the app will be lost.":
        "Những gì chưa lưu trong ứng dụng sẽ mất.",
    "No apps yet":
        "Chưa có ứng dụng nào",
    "Add an app first. The text preview runs inside an app's environment.":
        "Hãy thêm một ứng dụng trước. Cửa sổ xem thử chữ chạy trong môi trường của ứng dụng đó.",
    "Opening the text preview…":
        "Đang mở cửa sổ xem thử chữ…",
    "Choose a Wine environment folder (with drive_c inside)":
        "Chọn thư mục môi trường Wine (có drive_c bên trong)",
    "Not a Wine environment":
        "Không phải môi trường Wine",
    "“{0}” has no drive_c folder inside. Wine's default environment is at ~/.wine.":
        "“{0}” không có thư mục drive_c bên trong. Môi trường mặc định của Wine nằm ở ~/.wine.",
    "An app is running":
        "Có ứng dụng đang chạy",
    "Close every Windows program in this environment and try again.":
        "Hãy đóng mọi ứng dụng Windows trong môi trường này rồi thử lại.",
    "Fix applied":
        "Đã vá xong",
    "Apps in “{0}” now show Vietnamese, Korean, Japanese and Chinese. Emoji in buttons and lists appear only when run with Wine GUI.":
        "Ứng dụng trong “{0}” giờ hiện đủ tiếng Việt, Hàn, Nhật, Trung. Emoji trong nút bấm và danh sách chỉ có khi chạy bằng Wine GUI.",
    "Install and run Windows programs and games on Linux, with Vietnamese, Korean, Japanese, Chinese and emoji shown correctly.":
        "Cài và chạy ứng dụng, game Windows trên Linux, với tiếng Việt, Hàn, Nhật, Trung và emoji hiển thị đúng.",
    "Nothing yet.":
        "Chưa có gì.",
    "Copy log":
        "Chép nhật ký",
    "Uninstall {0}":
        "Gỡ {0}",
    "Uninstall {0}?":
        "Gỡ {0}?",
    "Uninstall":
        "Gỡ",
    "Downloading… {0}%":
        "Đang tải… {0}%",
    "Installing… {0}%":
        "Đang cài… {0}%",
    "Updating the package lists":
        "Đang cập nhật danh sách gói",
    "Looking for a suitable Wine":
        "Đang tìm bản Wine phù hợp",
    "Cannot reach {0} yet. If a firewall asks, allow it. Trying again":
        "Chưa kết nối được tới {0}. Nếu tường lửa hỏi, hãy cho phép. Đang thử lại",
    "the system's package sources":
        "kho phần mềm của hệ thống",
}
