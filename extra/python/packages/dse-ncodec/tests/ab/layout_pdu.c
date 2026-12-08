// Copyright 2026 Robert Bosch GmbH
//
// SPDX-License-Identifier: Apache-2.0

// AB codec PDU types only (pdu.h). Compared with ncodec/ab/pdu.py.

#include <stddef.h>
#include <stdio.h>
#include <dse/ncodec/codec.h>
#include <dse/ncodec/interface/pdu.h>

#define SIZE_OF(type) printf("sizeof(" #type ")=%zu\n", sizeof(type))
#define OFFSET_OF(type, field)                                                 \
    printf("offsetof(" #type "," #field ")=%zu\n", offsetof(type, field))


int main(void)
{
    SIZE_OF(NCodecPduCanMessageMetadata);
    SIZE_OF(NCodecPdu);

    OFFSET_OF(NCodecPduCanMessageMetadata, frame_type);
    OFFSET_OF(NCodecPduCanMessageMetadata, interface_id);
    OFFSET_OF(NCodecPduCanMessageMetadata, network_id);

    OFFSET_OF(NCodecPdu, payload);
    OFFSET_OF(NCodecPdu, payload_len);
    OFFSET_OF(NCodecPdu, ecu_id);
    OFFSET_OF(NCodecPdu, swc_id);
    OFFSET_OF(NCodecPdu, transport_type);
    OFFSET_OF(NCodecPdu, transport);
    OFFSET_OF(NCodecPdu, transport.can_message.network_id);
    OFFSET_OF(NCodecPdu, simulation_time);
    OFFSET_OF(NCodecPdu, pdu_time);
    return 0;
}
