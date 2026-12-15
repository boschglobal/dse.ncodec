# Copyright 2026 Robert Bosch GmbH
#
# SPDX-License-Identifier: Apache-2.0

"""Two NCodec nodes exchange a CAN PDU through a stream.

Run with the installed package: python two_nodes.py
"""

from dse import ncodec
from dse.ncodec import CanMeta, Pdu, ab


def main() -> None:
    # Different swc_id per node: a node drops PDUs that carry its own swc_id.
    with ncodec.open(swc_id=1, ecu_id=1) as sender, ncodec.open(swc_id=2, ecu_id=2) as receiver:
        meta = CanMeta(frame_format=ab.PDU_CAN_BASE_FRAME, interface_id=1, network_id=1)
        sender.write(Pdu(id=0x123, data=b"Hello", meta=meta))
        sender.flush()  # encode into the stream

        # In a simulation these bytes travel over the bus.
        receiver.set_stream_bytes(sender.stream_bytes())
        while (rx := receiver.read()) is not None:  # None = no more PDUs
            print(f"id={rx.id:#x} from swc={rx.swc_id} data={rx.data!r}")
            match rx.meta:
                case CanMeta(frame_format=fmt, interface_id=interface):
                    print(f"  can: format={fmt} interface={interface}")
                case _:
                    print(f"  transport {rx.transport_type} is not handled here")


if __name__ == "__main__":
    main()
