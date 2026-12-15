import streamlit as st
import speedtest
import psutil
import time
import pandas as pd

st.set_page_config(
    page_title="WiFi Speed & Usage Monitor",
    page_icon="📶",
    layout="wide"
)

st.title("📶 Monitor Kecepatan & Penggunaan Jaringan WiFi")
st.markdown("Aplikasi untuk menguji kecepatan internet (Speedtest) dan memantau trafik penggunaan WiFi secara real-time.")

tab1, tab2 = st.tabs(["🚀 Tes Kecepatan (Speedtest)", "📊 Penggunaan Data WiFi (Real-time)"])

with tab1:
    st.subheader("Uji Kecepatan Koneksi Internet")
    st.write("Klik tombol di bawah untuk mengukur kecepatan Download, Upload, dan Ping jaringan Anda.")

    if st.button("Mulai Tes Kecepatan", type="primary"):
        with st.spinner("Mencari server terbaik dan menguji jaringan... (membutuhkan waktu ~15-30 detik)"):
            try:
                stt = speedtest.Speedtest()
                stt.get_best_server()

                download_speed = stt.download() / 1_000_000
                upload_speed = stt.upload() / 1_000_000
                ping_result = stt.results.ping
                server_info = stt.results.server

                st.success(f"Tes selesai! Terhubung ke server: **{server_info['sponsor']}** ({server_info['name']}, {server_info['country']})")

                col1, col2, col3 = st.columns(3)
                col1.metric("⬇️ Download", f"{download_speed:.2f} Mbps")
                col2.metric("⬆️ Upload", f"{upload_speed:.2f} Mbps")
                col3.metric("⏱️ Ping", f"{ping_result:.1f} ms")

            except Exception as e:
                st.error(f"Gagal melakukan tes kecepatan. Pastikan internet terhubung. Detail error: {e}")

with tab2:
    st.subheader("Pemantauan Trafik & Kuota WiFi")

    interfaces = list(psutil.net_if_counters().keys())

    default_idx = 0
    for i, iface in enumerate(interfaces):
        if "wi-fi" in iface.lower() or "wlan" in iface.lower():
            default_idx = i
            break

    selected_iface = st.selectbox("Pilih Antarmuka Jaringan (Interface):", interfaces, index=default_idx)

    def format_bytes(size):
        power = 2**10
        n = 0
        power_labels = {0: 'B', 1: 'KB', 2: 'MB', 3: 'GB', 4: 'TB'}
        while size > power:
            size /= power
            n += 1
        return f"{size:.2f} {power_labels[n]}"

    col_btn1, col_btn2 = st.columns([1, 4])
    start_monitor = col_btn1.checkbox("Mulai Live Monitor", value=False)
    duration = col_btn2.slider("Durasi pantauan otomatis (detik)", min_value=10, max_value=300, value=30)

    metrics_placeholder = st.empty()
    chart_placeholder = st.empty()

    net_io = psutil.net_io_counters(pernic=True).get(selected_iface)
    if net_io and not start_monitor:
        with metrics_placeholder.container():
            st.info(f"Total penggunaan data pada **{selected_iface}** sejak perangkat dinyalakan:")
            c1, c2 = st.columns(2)
            c1.metric("Total Data Diterima (Download)", format_bytes(net_io.bytes_recv))
            c2.metric("Total Data Dikirim (Upload)", format_bytes(net_io.bytes_sent))

    if start_monitor:
        history_data = []
        prev_io = psutil.net_io_counters(pernic=True).get(selected_iface)

        for _ in range(duration):
            time.sleep(1)
            curr_io = psutil.net_io_counters(pernic=True).get(selected_iface)

            dl_speed_kb = (curr_io.bytes_recv - prev_io.bytes_recv) / 1024
            ul_speed_kb = (curr_io.bytes_sent - prev_io.bytes_sent) / 1024
            prev_io = curr_io

            timestamp = time.strftime("%H:%M:%S")
            history_data.append({
                "Waktu": timestamp,
                "Download (KB/s)": round(dl_speed_kb, 2),
                "Upload (KB/s)": round(ul_speed_kb, 2)
            })

            with metrics_placeholder.container():
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Kecepatan Unduh Saat Ini", f"{dl_speed_kb:.1f} KB/s")
                m2.metric("Kecepatan Unggah Saat Ini", f"{ul_speed_kb:.1f} KB/s")
                m3.metric("Total Unduh (Sesi Sistem)", format_bytes(curr_io.bytes_recv))
                m4.metric("Total Unggah (Sesi Sistem)", format_bytes(curr_io.bytes_sent))

            df = pd.DataFrame(history_data).set_index("Waktu")
            chart_placeholder.line_chart(df)

        st.success("Sesi pemantauan selesai. Centang ulang kotak untuk memantau kembali.")
