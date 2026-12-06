FAULTS = {0: "none", 1: "ribbon_empty", 2: "paper_empty", 3: "paper_jam",
          4: "mode_pos_error", 5: "no_cartridge", 6: "battery_low",
          9: "paper_not_clear", 10: "temp_wait"}
PASSES = {0: "yellow", 1: "magenta", 2: "cyan", 3: "protective_coat"}
COUNTERS = (
    "power_on prints yellow_search pickups magenta_search cyan_search overcoat_search "
    "success fail yellow_fail magenta_fail cyan_fail overcoat_fail pickup_fail pickup_retry "
    "yellow_retry paper_sensor_on disconnect_preheating cartridge_removed_after_pickup "
    "battery_low power_off_button power_off_auto firmware_updates firmware_update_fail "
    "camera_updates camera_update_fail bluetooth_prints camera_prints usb_prints"
).split()

def decode_status(packet):
    if len(packet) < 4:
        raise ValueError("status header requires 4 bytes")
    op, stage, error = packet[1:4]
    fields = dict(raw=packet.hex(), operation=op, stage=stage, error=error,
                  reachability="online", printer_fault=FAULTS.get(error,"unknown"),
                  print_pass=PASSES.get(stage) if op == 1 else None)
    if len(packet) >= 10:
        major, minor = packet[8:10]
        modern_layout = (major, minor) >= (26, 11)
        fields.update(model_code=packet[0], firmware_major=major, firmware_minor=minor,
                      temperature_raw=int.from_bytes(packet[6:8],"big"),
                      power_value_raw=packet[5] if modern_layout else int.from_bytes(packet[4:6],"big"),
                      power_flag_raw=packet[4] if modern_layout else None)
    if len(packet) >= 15:
        fields.update(model_variant_raw=packet[12], camera_esp_version_raw=packet[13],
                      media_code_raw=packet[14])
    if len(packet) >= 12:
        fields.update(copy_index_raw=packet[10], job_copy_total=packet[11])
        if op == 1:
            fields["current_copy"] = packet[10] + 1
    return fields

def decode_info(packet):
    if len(packet) < 343:
        raise ValueError(f"printer info requires 343 bytes, received {len(packet)}")
    def field(start, size):
        return packet[start:start+size].split(b"\0",1)[0].decode("utf-8", errors="replace").strip()
    return dict(length=len(packet),serial_number=field(0,32),mfd=field(32,32),
                device_name=field(64,24),mac=packet[88:94].hex(":"),
                subtype=packet[94],paper_adjust=int.from_bytes(packet[95:99],"big",signed=True),
                engine_mode_stepper=packet[99],engine_tph_type=packet[100],
                tph_resistance=int.from_bytes(packet[101:103],"little"),bt_prefix=field(103,16),
                oem_name=field(119,64),oem_model=field(183,16),oem_bundle_seed=field(199,16),
                oem_bundle_id=field(215,64),oem_protocol=field(279,64))

def decode_job(record):
    flags = record[3]
    return dict(print_source=flags >> 6, ribbon_type=(flags >> 4) & 3,
                status=flags & 15, jpg_size=int.from_bytes(record[:3], "little"),
                start_battery=record[4], start_temperature=record[5],
                start_rs=record[6], start_ps=record[7], transfer_time=record[8],
                preheat_time=record[9], yellow_search_time=record[10], pickup_time=record[11],
                component_print_time=list(record[12:16]), component_back_time=list(record[16:19]),
                ribbon_search_time=list(record[19:22]), adjust_time=list(record[22:25]),
                eject_time=record[25], print_time=record[26], fw_major=record[27],
                fw_minor=record[28], camera_version=record[29])

def decode_statistics(packet):
    if len(packet) < 65:
        raise ValueError(f"statistics header requires 65 bytes, received {len(packet)}")
    counters = {name:int.from_bytes(packet[2*i:2*i+2],"little") for i,name in enumerate(COUNTERS)}
    result = dict(length=len(packet), raw=packet.hex(), counters=counters,
                  history_complete=False, history_layout="unresolved")
    # The Android parser puts the ring index first. This PD460 returned two
    # contiguous 32-byte records at byte 64 and the next free slot at byte 384.
    # Only decode a layout if the other candidate cannot be a ten-slot index.
    if len(packet) != 385:
        return result
    leading, trailing = packet[64], packet[384]
    if leading < 10 <= trailing:
        start, index, layout = 65, leading, "android_index_first"
    elif trailing < 10 <= leading:
        start, index, layout = 64, trailing, "pd460_index_last_inferred"
    else:
        return result
    records = []
    for slot in range(10):
        offset = start + slot * 32
        record = packet[offset:offset+32]
        if any(record):
            records.append(dict(slot=slot, **decode_job(record)))
    result.update(history_complete=True, history_layout=layout,
                  next_buffer_index=index, history=records)
    return result
