// Copyright 2026 Robert Bosch GmbH
//
// SPDX-License-Identifier: Apache-2.0

// AB codec frame types only (frame.h). Compared with ncodec/ab/frame.py.

#include <stddef.h>
#include <stdio.h>
#include <dse/ncodec/codec.h>
#include <dse/ncodec/interface/frame.h>

#define SIZE_OF(type) printf("sizeof(" #type ")=%zu\n", sizeof(type))
#define OFFSET_OF(type, field)                                                 \
    printf("offsetof(" #type "," #field ")=%zu\n", offsetof(type, field))


int main(void)
{
    SIZE_OF(NCodecCanMessage);

    OFFSET_OF(NCodecCanMessage, buffer);
    OFFSET_OF(NCodecCanMessage, len);
    OFFSET_OF(NCodecCanMessage, frame_type);
    OFFSET_OF(NCodecCanMessage, __reserved__);
    OFFSET_OF(NCodecCanMessage, sender);
    OFFSET_OF(NCodecCanMessage, sender.node_id);
    OFFSET_OF(NCodecCanMessage, sender.interface_id);
    OFFSET_OF(NCodecCanMessage, timing);
    OFFSET_OF(NCodecCanMessage, timing.arb);
    OFFSET_OF(NCodecCanMessage, timing.recv);
    return 0;
}
