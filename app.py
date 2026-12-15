from concurrent.futures import ThreadPoolExecutor, as_completed
import ipaddress
import socket
import time
import pandas as pd
import psutil
import requests
import speedtest
import streamlit as st

# Konfigurasi halaman Streamlit
st.set_page_config(
    page_title="WiFi Speed & Usage Monitor",
    page_icon="📶",
    layout="wide",
)

st.title("📶 Monitor Kecepatan & Penggunaan Jaringan WiFi")
st.markdown(
    "Aplikasi untuk menguji kecepatan internet (Speedtest), mengecek latensi ke IP Address target, "
    "menghasilkan trafik uji coba terukur, dan memantau penggunaan data secara real-time."
)

tab1, tab2 = st.tabs([
    "🚀 Tes Kecepatan & IP Target",
    "📊 Penggunaan Data & Uji Trafik Besar",
])

# ==========================================
# TAB 1: SPEEDTEST & CEK IP ADDRESS TARGET
# ==========================================
with tab1:
    st.subheader("Uji Kecepatan Koneksi Internet")
    st.write(
        "Klik tombol di bawah untuk mengukur kecepatan Download, Upload, dan Ping jaringan Anda."
    )

    if st.button("Mulai Tes Kecepatan", type="primary"):
        with st.spinner(
            "Mencari server terbaik dan menguji jaringan... (membutuhkan waktu ~15-30 detik)"
        ):
            try:
                stt = speedtest.Speedtest()
                stt.get_best_server()

                download_speed = stt.download() / 1_000_000
                upload_speed = stt.upload() / 1_000_000
                ping_result = stt.results.ping
                server_info = stt.results.server

                st.success(
                    f"Tes selesai! Terhubung ke server: **{server_info['sponsor']}** "
                    f"({server_info['name']}, {server_info['country']})"
                )

                col1, col2, col3 = st.columns(3)
                col1.metric("⬇️ Download", f"{download_speed:.2f} Mbps")
                col2.metric("⬆️ Upload", f"{upload_speed:.2f} Mbps")
                col3.metric("⏱️ Ping", f"{ping_result:.1f} ms")

            except Exception as e:
                st.error(
                    f"Gagal melakukan tes kecepatan. Pastikan internet terhubung. Detail error: {e}"
                )

    st.divider()
    st.subheader("🎯 Cek Latensi ke IP Address Tertentu")
    st.write(
        "Masukkan IP Address (IPv4 atau IPv6) serta port untuk mengukur waktu respons koneksi (RTT)."
    )

    c_ip, c_port = st.columns([3, 1])
    target_ip = c_ip.text_input(
        "Masukkan IP Address Target",
        placeholder="Contoh: 8.8.8.8 atau 192.168.1.1",
        value="8.8.8.8",
    )
    target_port = c_port.number_input(
        "Port",
        min_value=1,
        max_value=65535,
        value=53,
    )

    if st.button("Cek Koneksi IP"):
        ip_clean = target_ip.strip()
        try:
            ip_obj = ipaddress.ip_address(ip_clean)
            family = socket.AF_INET6 if ip_obj.version == 6 else socket.AF_INET

            rtts = []
            for _ in range(4):
                start_t = time.perf_counter()
                sock = socket.socket(family, socket.SOCK_STREAM)
                sock.settimeout(2.0)
                try:
                    sock.connect((str(ip_obj), int(target_port)))
                    elapsed_ms = (time.perf_counter() - start_t) * 1000
                    rtts.append(round(elapsed_ms, 2))
                except Exception:
                    rtts.append(None)
                finally:
                    sock.close()
                time.sleep(0.2)

            valid_rtts = [r for r in rtts if r is not None]
            if valid_rtts:
                avg_rtt = sum(valid_rtts) / len(valid_rtts)
                st.success(
                    f"Terhubung ke **{ip_obj}** (IPv{ip_obj.version}) pada port **{int(target_port)}**"
                )
                m1, m2, m3 = st.columns(3)
                m1.metric("Rata-rata Latensi", f"{avg_rtt:.2f} ms")
                m2.metric("Latensi Terendah", f"{min(valid_rtts):.2f} ms")
                m3.metric("Percobaan Berhasil", f"{len(valid_rtts)} / 4")
                st.caption(f"Detail percobaan (ms): {rtts}")
            else:
                st.warning(
                    f"Tidak ada respons TCP dari **{ip_obj}** pada port **{int(target_port)}** "
                    "(host mati, IP tidak terjangkau, atau port tertutup/terblokir firewall)."
                )

        except ValueError:
            st.error(
                "Format IP Address tidak valid. Masukkan IPv4 (contoh: `192.168.1.1`) atau IPv6 yang benar."
            )

# ==========================================
# TAB 2: PEMANTAUAN PENGGUNAAN & UJI TRAFIK BESAR
# ==========================================
with tab2:
    st.subheader("Pemantauan Trafik & Kuota Jaringan")

    pernic_counters = psutil.net_io_counters(pernic=True) or {}
    interfaces = list(pernic_counters.keys())

    def format_bytes(size):
        power = 2**10
        n = 0
        power_labels = {0: "B", 1: "KB", 2: "MB", 3: "GB", 4: "TB"}
        while size > power:
            size /= power
            n += 1
        return f"{size:.2f} {power_labels[n]}"

    if not interfaces:
        st.warning(
            "Tidak ada antarmuka jaringan per-NIC yang terdeteksi di lingkungan ini. "
            "Menampilkan statistik total sistem."
        )
        total_io = psutil.net_io_counters()
        if total_io:
            c1, c2 = st.columns(2)
            c1.metric("Total Data Diterima (Download)", format_bytes(total_io.bytes_recv))
            c2.metric("Total Data Dikirim (Upload)", format_bytes(total_io.bytes_sent))
    else:
        default_idx = 0
        for i, iface in enumerate(interfaces):
            if "wi-fi" in iface.lower() or "wlan" in iface.lower() or "eth" in iface.lower():
                default_idx = i
                break

        selected_iface = st.selectbox(
            "Pilih Antarmuka Jaringan (Interface):",
            interfaces,
            index=default_idx,
        )

        addrs = psutil.net_if_addrs().get(selected_iface, [])
        ip_list = [
            a.address for a in addrs
            if a.family in (socket.AF_INET, socket.AF_INET6)
        ]
        if ip_list:
            st.caption(f"IP Address aktif pada **{selected_iface}**: `{', '.join(ip_list)}`")

        st.divider()
        st.markdown("### ⚡ Uji Transfer Data Besar (Paralel)")
        st.write(
            "Pilih target total data uji coba dan jumlah koneksi paralel untuk memicu trafik unduh besar "
            "dan melihat lonjakan pada metrik serta grafik di bawah."
        )

        g_col1, g_col2, g_col3 = st.columns([2, 2, 2])
        target_mb = g_col1.selectbox(
            "Target Volume Data Uji (MB)",
            options=[100, 250, 500, 1024],
            index=1,
        )
        workers = g_col2.slider(
            "Koneksi Paralel (Workers)",
            min_value=1,
            max_value=8,
            value=4,
        )
        run_burst = g_col3.button("Mulai Uji Trafik Besar", type="secondary")

        def download_chunk_stream(num_bytes, timeout_sec=60):
            url = f"https://speed.cloudflare.com/__down?bytes={int(num_bytes)}"
            downloaded = 0
            with requests.get(url, stream=True, timeout=timeout_sec) as resp:
                resp.raise_for_status()
                for chunk in resp.iter_content(chunk_size=1024 * 512):  # 512 KB per chunk
                    if chunk:
                        downloaded += len(chunk)
            return downloaded

        if run_burst:
            total_target_bytes = int(target_mb) * 1024 * 1024
            per_worker_bytes = total_target_bytes // int(workers)
            remainder_bytes = total_target_bytes % int(workers)

            start_burst = time.perf_counter()
            completed_bytes = 0
            progress_bar = st.progress(0)
            status_text = st.empty()

            try:
                with ThreadPoolExecutor(max_workers=int(workers)) as executor:
                    futures = []
                    for idx in range(int(workers)):
                        alloc = per_worker_bytes + (remainder_bytes if idx == 0 else 0)
                        futures.append(executor.submit(download_chunk_stream, alloc))

                    for fut in as_completed(futures):
                        completed_bytes += fut.result()
                        pct = min(1.0, completed_bytes / total_target_bytes)
                        progress_bar.progress(pct)
                        elapsed = max(0.01, time.perf_counter() - start_burst)
                        throughput_mbps = (completed_bytes * 8) / (elapsed * 1_000_000)
                        status_text.info(
                            f"Tertransfer: **{format_bytes(completed_bytes)}** / "
                            f"**{format_bytes(total_target_bytes)}** | "
                            f"Rata-rata throughput: **{throughput_mbps:.2f} Mbps**"
                        )

                total_elapsed = max(0.01, time.perf_counter() - start_burst)
                final_mbps = (completed_bytes * 8) / (total_elapsed * 1_000_000)
                st.success(
                    f"Selesai mengunduh **{format_bytes(completed_bytes)}** dalam "
                    f"**{total_elapsed:.2f} detik** (**{final_mbps:.2f} Mbps**)."
                )
            except Exception as exc:
                st.error(f"Uji transfer data terhenti atau gagal: {exc}")

        st.divider()
        st.markdown("### 📈 Live Monitor Antarmuka")

        col_btn1, col_btn2 = st.columns([1, 4])
        start_monitor = col_btn1.checkbox("Mulai Live Monitor", value=False)
        duration = col_btn2.slider(
            "Durasi pantauan otomatis (detik)",
            min_value=10,
            max_value=300,
            value=30,
        )

        metrics_placeholder = st.empty()
        chart_placeholder = st.empty()

        net_io = pernic_counters.get(selected_iface)
        if net_io and not start_monitor:
            with metrics_placeholder.container():
                st.info(
                    f"Total penggunaan data pada **{selected_iface}** sejak host/container dinyalakan:"
                )
                c1, c2 = st.columns(2)
                c1.metric("Total Data Diterima (Download)", format_bytes(net_io.bytes_recv))
                c2.metric("Total Data Dikirim (Upload)", format_bytes(net_io.bytes_sent))

        if start_monitor and net_io:
            history_data = []
            prev_io = net_io

            for _ in range(duration):
                time.sleep(1)
                curr_all = psutil.net_io_counters(pernic=True) or {}
                curr_io = curr_all.get(selected_iface)
                if not curr_io:
                    st.warning(f"Antarmuka **{selected_iface}** tidak lagi tersedia.")
                    break

                dl_speed_kb = (curr_io.bytes_recv - prev_io.bytes_recv) / 1024
                ul_speed_kb = (curr_io.bytes_sent - prev_io.bytes_sent) / 1024
                prev_io = curr_io

                timestamp = time.strftime("%H:%M:%S")
                history_data.append({
                    "Waktu": timestamp,
                    "Download (KB/s)": round(dl_speed_kb, 2),
                    "Upload (KB/s)": round(ul_speed_kb, 2),
                })

                with metrics_placeholder.container():
                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Kecepatan Unduh Saat Ini", f"{dl_speed_kb:.1f} KB/s")
                    m2.metric("Kecepatan Unggah Saat Ini", f"{ul_speed_kb:.1f} KB/s")
                    m3.metric("Total Unduh (Sesi Host)", format_bytes(curr_io.bytes_recv))
                    m4.metric("Total Unggah (Sesi Host)", format_bytes(curr_io.bytes_sent))

                df = pd.DataFrame(history_data).set_index("Waktu")
                chart_placeholder.line_chart(df)

            st.success("Sesi pemantauan selesai. Centang ulang kotak untuk memantau kembali.")
