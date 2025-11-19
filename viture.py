import usb.core
import usb.util
import sys
import argparse
import time

# VITURE Pro XR Glasses
VID = 0x35ca
PID = 0x101d

def find_device():
    dev = usb.core.find(idVendor=VID, idProduct=PID)
    return dev

def send_raw_command(dev, payload_hex):
    interface_number = 2 # Endpoint 2 is associated with Interface 2? Need to check. 
    # Usually Endpoint Address 0x02 is on Interface 0, 1, or 2.
    # lsusb -v would help, but we can just try claiming the interface that owns endpoint 2.
    # Based on typical USB, Endpoint 2 is likely on Interface 2 or 3.
    # We'll iterate interfaces to find the one with Endpoint 0x02 (OUT).
    
    cfg = dev.get_active_configuration()
    target_interface = None
    
    for intf in cfg:
        for ep in intf:
            if ep.bEndpointAddress == 0x02:
                target_interface = intf
                break
        if target_interface:
            break
            
    if not target_interface:
        print("Could not find interface with Endpoint 0x02")
        return

    interface_num = target_interface.bInterfaceNumber
    print(f"Found Endpoint 0x02 on Interface {interface_num}")

    if dev.is_kernel_driver_active(interface_num):
        try:
            dev.detach_kernel_driver(interface_num)
            print("Detached kernel driver")
        except usb.core.USBError as e:
            print(f"Could not detach kernel driver: {e}")

    try:
        usb.util.claim_interface(dev, interface_num)
    except usb.core.USBError as e:
        print(f"Could not claim interface: {e}")
        return

    payload = bytearray.fromhex(payload_hex)
    
    try:
        print(f"Sending {len(payload)} bytes: {payload.hex()}")
        dev.write(0x02, payload)
        print("Command sent.")
    except usb.core.USBError as e:
        print(f"Error writing to endpoint: {e}")

    usb.util.release_interface(dev, interface_num)

def main():
    parser = argparse.ArgumentParser(description="Control Viture Glasses")
    parser.add_argument("--state", choices=["on", "off"], help="Set transparency state")
    parser.add_argument("--refresh", choices=["60", "90", "120"], help="Set refresh rate (Hz)")
    parser.add_argument("--brightness", type=int, choices=range(9), help="Set brightness (0-8)")
    parser.add_argument("--custom", help="Send custom hex payload")
    parser.add_argument("--info", action="store_true", help="Show device info and exit")
    
    args = parser.parse_args()
    
    dev = find_device()
    if not dev:
        print("Viture Glasses not found")
        sys.exit(1)
    
    print(f"Found Viture Glasses: {dev.manufacturer} {dev.product} (VID: {VID:04x} PID: {PID:04x})")

    if args.info:
        print("Configurations:")
        for cfg in dev:
            print(f"  Config {cfg.bConfigurationValue}:")
            for intf in cfg:
                print(f"    Interface {intf.bInterfaceNumber}, Alt {intf.bAlternateSetting}")
                for ep in intf:
                    print(f"      Endpoint {ep.bEndpointAddress:02x} ({'OUT' if usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_OUT else 'IN'})")
        return

    # Base template (from capture ON)
    # fffe6fa60d00007b6c8ccf4f7918 0e 000000 01 ...
    TEMPLATE = bytearray.fromhex("fffe6fa60d00007b6c8ccf4f79180e00000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000")
    
    def build_payload(msg_type, value):
        p = TEMPLATE[:]
        p[14] = msg_type
        p[18] = value
        return p.hex()

    if args.state == "on":
        send_raw_command(dev, build_payload(0x0e, 0x01))
    elif args.state == "off":
        send_raw_command(dev, build_payload(0x0e, 0x00))
    elif args.refresh == "60":
        send_raw_command(dev, build_payload(0x08, 0x31))
    elif args.refresh == "90":
        send_raw_command(dev, build_payload(0x08, 0x33))
    elif args.refresh == "120":
        send_raw_command(dev, build_payload(0x08, 0x34))
    elif args.brightness is not None:
        send_raw_command(dev, build_payload(0x06, args.brightness))
    elif args.custom:
        send_raw_command(dev, args.custom)
    else:
        print("Please specify --state, --refresh, --brightness, or --custom")

if __name__ == "__main__":
    main()
