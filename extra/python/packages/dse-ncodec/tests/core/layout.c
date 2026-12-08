// Copyright 2026 Robert Bosch GmbH
//
// SPDX-License-Identifier: Apache-2.0

// Core types only (codec.h). Compared with ncodec/structs.py.

#include <stddef.h>
#include <stdio.h>
#include <dse/ncodec/codec.h>

#define SIZE_OF(type) printf("sizeof(" #type ")=%zu\n", sizeof(type))
#define OFFSET_OF(type, field)                                                 \
    printf("offsetof(" #type "," #field ")=%zu\n", offsetof(type, field))


int main(void)
{
    SIZE_OF(NCodecConfigItem);
    SIZE_OF(NCodecUtimeOperation);
    SIZE_OF(NCodecStreamVTable);
    SIZE_OF(NCodecVTable);
    SIZE_OF(NCodecTraceVTable);
    SIZE_OF(NCodecInstance);

    OFFSET_OF(NCodecInstance, codec);
    OFFSET_OF(NCodecInstance, stream);
    OFFSET_OF(NCodecInstance, trace);
    OFFSET_OF(NCodecInstance, private);
    OFFSET_OF(NCodecUtimeOperation, step_size);
    OFFSET_OF(NCodecUtimeOperation, broadcast);
    return 0;
}
