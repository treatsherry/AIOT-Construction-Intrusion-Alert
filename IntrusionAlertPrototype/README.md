# IntrusionAlertPrototype

AMB82-MINI 工地危險區域影像警示原型。使用 YOLOv4-tiny 辨識人物，依人物框底部中心點與 ROI 判斷 SAFE／WARNING，顯示事件數並提供 RTSP／網頁預覽。

## 設定

將 `WiFiCredentials.example.h` 複製為 `WiFiCredentials.h`，填入自己的 Wi-Fi 資訊。不要將真正的帳密上傳至 GitHub。使用 Arduino IDE 選擇 AMB82-MINI 後編譯與燒錄。

超聲波距離測試的 100 cm 讀值仍不穩定；程式中的警示判斷目前以影像人物位置為主，距離資料尚未納入警示條件。
