// Copyright 2026 Robert Bosch GmbH
//
// SPDX-License-Identifier: Apache-2.0

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <dse/ncodec/codec.h>
#include <dse/ncodec/interface/pdu.h>
#include <dse/ncodec/stream/stream.h>

#ifdef _WIN32
#define FMI_EXPORT __declspec(dllexport)
#else
#define FMI_EXPORT __attribute__((visibility("default")))
#endif

typedef void*        Component;
typedef unsigned int ValueReference;
typedef const char*  String;
typedef int          Status;
enum { OK = 0, Error = 3 };

typedef struct {
    void (*logger)(void*, String, Status, String, String, ...);
    void* (*allocateMemory)(size_t, size_t);
    void (*freeMemory)(void*);
    void (*stepFinished)(void*, Status);
    void* environment;
} Callbacks;

/* Same MIMEtype as the can_rx and can_tx annotations in modelDescription.xml.
 */
#define MIMETYPE                                                               \
    "application/x-automotive-bus; interface=stream; type=pdu; schema=fbs; "   \
    "swc_id=23; ecu_id=5"

enum { COUNTER = 1, CAN_RX, CAN_TX };

typedef struct {
    double  counter;
    char*   can_rx; /* ASCII85 encoded PDU stream, set by the importer. */
    char*   can_tx; /* ASCII85 encoded PDU stream, from the last step. */
    NCODEC* rx;
    NCODEC* tx;
    void (*freeMemory)(void*);
} Network;

static NCODEC* codec_open(void)
{
    NCODEC* nc = ncodec_create(MIMETYPE);
    if (nc) ((NCodecInstance*)nc)->stream = ncodec_buffer_stream_create(0);
    return nc;
}

static NCodecStreamVTable* codec_stream(NCODEC* nc)
{
    return ((NCodecInstance*)nc)->stream;
}

static void network_reset(Network* n)
{
    n->counter = 0;
    free(n->can_rx);
    free(n->can_tx);
    n->can_rx = n->can_tx = NULL;
    ncodec_truncate(n->rx);
    ncodec_truncate(n->tx);
}

FMI_EXPORT String fmi2GetTypesPlatform(void)
{
    return "default";
}
FMI_EXPORT String fmi2GetVersion(void)
{
    return "2.0";
}

FMI_EXPORT void fmi2FreeInstance(Component c)
{
    Network* n = c;
    if (!n) return;
    free(n->can_rx);
    free(n->can_tx);
    if (n->rx) ncodec_close(n->rx);
    if (n->tx) ncodec_close(n->tx);
    n->freeMemory(n);
}

FMI_EXPORT Component fmi2Instantiate(String name, int type, String guid,
    String resource, const Callbacks* callbacks, int visible, int logging)
{
    (void)resource;
    (void)visible;
    (void)logging;
    if (!name || !guid ||
        strcmp(guid, "{22f1d258-1026-49ed-bad9-318356a4f292}") || type != 1 ||
        !callbacks || !callbacks->allocateMemory || !callbacks->freeMemory) {
        return NULL;
    }
    Network* n = callbacks->allocateMemory(1, sizeof(Network));
    if (!n) return NULL;
    n->freeMemory = callbacks->freeMemory;
    n->rx = codec_open();
    n->tx = codec_open();
    if (!n->rx || !n->tx || !codec_stream(n->rx) || !codec_stream(n->tx)) {
        fmi2FreeInstance(n);
        return NULL;
    }
    return n;
}

FMI_EXPORT Status fmi2SetDebugLogging(
    Component c, int logging, size_t n, const String categories[])
{
    (void)logging;
    (void)n;
    (void)categories;
    return c ? OK : Error;
}

FMI_EXPORT Status fmi2SetupExperiment(Component c, int toleranceDefined,
    double tolerance, double startTime, int stopTimeDefined, double stopTime)
{
    (void)toleranceDefined;
    (void)tolerance;
    (void)startTime;
    (void)stopTimeDefined;
    (void)stopTime;
    return c ? OK : Error;
}

FMI_EXPORT Status fmi2EnterInitializationMode(Component c)
{
    return c ? OK : Error;
}
FMI_EXPORT Status fmi2ExitInitializationMode(Component c)
{
    return c ? OK : Error;
}
FMI_EXPORT Status fmi2Terminate(Component c)
{
    return c ? OK : Error;
}
FMI_EXPORT Status fmi2Reset(Component c)
{
    if (!c) return Error;
    network_reset(c);
    return OK;
}

FMI_EXPORT Status fmi2DoStep(
    Component c, double time, double step, int noSetState)
{
    (void)noSetState;
    Network* n = c;
    if (!n || step <= 0) return Error;

    /* Load the PDU stream set on can_rx, then consume its CAN messages. */
    ncodec_truncate(n->rx);
    if (n->can_rx) {
        size_t len = 0;
        char*  data = ncodec_ascii85_decode(n->can_rx, &len);
        if (!data) return Error;
        codec_stream(n->rx)->write(n->rx, (uint8_t*)data, len);
        free(data);
        ncodec_seek(n->rx, 0, NCODEC_SEEK_SET);
        free(n->can_rx);
        n->can_rx = NULL;
    }
    while (1) {
        NCodecPdu msg = { 0 };
        if (ncodec_read(n->rx, &msg) < 0) break;
        printf("[%.4f] FMU Message RX: id=%u data=%s\n", time, msg.id,
            msg.payload ? (const char*)msg.payload : "");
        fflush(stdout);
    }

    /* Increment the counter. */
    n->counter += 1;

    /* Send a CAN message carrying the counter. */
    uint8_t payload[1] = { (uint8_t)(uint64_t)n->counter };
    NCodecPdu msg = {
        .id = 0x42,
        .payload = payload,
        .payload_len = sizeof(payload),
        .swc_id = 42, /* Differs from the FMU's swc_id, so it is not filtered on RX. */
        .transport_type = NCodecPduTransportTypeCan,
        .transport.can_message = {
            .frame_format = NCodecPduCanFrameFormatBase,
            .frame_type = NCodecPduCanFrameTypeData,
        },
    };
    ncodec_truncate(n->tx);
    if (ncodec_write(n->tx, &msg) < 0 || ncodec_flush(n->tx) < 0) return Error;

    /* Encode the PDU stream for can_tx. */
    uint8_t* data = NULL;
    size_t   len = 0;
    ncodec_seek(n->tx, 0, NCODEC_SEEK_SET);
    codec_stream(n->tx)->read(n->tx, &data, &len, NCODEC_POS_NC);
    char* encoded = ncodec_ascii85_encode(data ? (char*)data : "", len);
    if (!encoded) return Error;
    free(n->can_tx);
    n->can_tx = encoded;
    return OK;
}

FMI_EXPORT Status fmi2GetReal(
    Component c, const ValueReference vr[], size_t n, double values[])
{
    if (!c || (n && (!vr || !values))) return Error;
    for (size_t i = 0; i < n; ++i) {
        if (vr[i] != COUNTER) return Error;
        values[i] = ((Network*)c)->counter;
    }
    return OK;
}

FMI_EXPORT Status fmi2GetString(
    Component c, const ValueReference vr[], size_t n, String values[])
{
    Network* network = c;
    if (!network || (n && (!vr || !values))) return Error;
    for (size_t i = 0; i < n; ++i) {
        String value;
        if (vr[i] == CAN_RX) {
            value = network->can_rx;
        } else if (vr[i] == CAN_TX) {
            value = network->can_tx;
        } else {
            return Error;
        }
        values[i] = value ? value : "";
    }
    return OK;
}

FMI_EXPORT Status fmi2SetString(
    Component c, const ValueReference vr[], size_t n, const String values[])
{
    Network* network = c;
    if (!network || (n && (!vr || !values))) return Error;
    for (size_t i = 0; i < n; ++i) {
        if (vr[i] != CAN_RX || !values[i]) return Error;
    }
    for (size_t i = 0; i < n; ++i) {
        size_t size = strlen(values[i]) + 1;
        char*  value = malloc(size);
        if (!value) return Error;
        memcpy(value, values[i], size);
        free(network->can_rx);
        network->can_rx = value;
    }
    return OK;
}

/* The remaining FMI entry points are unsupported by this FMU. */
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-parameter"
#endif
#define UNSUPPORTED(name, args)                                                \
    FMI_EXPORT Status name args                                                \
    {                                                                          \
        return Error;                                                          \
    }
UNSUPPORTED(fmi2SetReal,
    (Component c, const ValueReference vr[], size_t n, const double v[]))
UNSUPPORTED(
    fmi2GetInteger, (Component c, const ValueReference vr[], size_t n, int v[]))
UNSUPPORTED(fmi2SetInteger,
    (Component c, const ValueReference vr[], size_t n, const int v[]))
UNSUPPORTED(
    fmi2GetBoolean, (Component c, const ValueReference vr[], size_t n, int v[]))
UNSUPPORTED(fmi2SetBoolean,
    (Component c, const ValueReference vr[], size_t n, const int v[]))
UNSUPPORTED(fmi2GetFMUstate, (Component c, void** state))
UNSUPPORTED(fmi2SetFMUstate, (Component c, void* state))
UNSUPPORTED(fmi2FreeFMUstate, (Component c, void** state))
UNSUPPORTED(
    fmi2SerializedFMUstateSize, (Component c, void* state, size_t* size))
UNSUPPORTED(fmi2SerializeFMUstate,
    (Component c, void* state, char bytes[], size_t size))
UNSUPPORTED(fmi2DeSerializeFMUstate,
    (Component c, const char bytes[], size_t size, void** state))
UNSUPPORTED(fmi2GetDirectionalDerivative,
    (Component c, const ValueReference unknown[], size_t nu,
        const ValueReference known[], size_t nk, const double seed[],
        double result[]))
UNSUPPORTED(fmi2SetRealInputDerivatives,
    (Component c, const ValueReference vr[], size_t n, const int order[],
        const double value[]))
UNSUPPORTED(fmi2GetRealOutputDerivatives,
    (Component c, const ValueReference vr[], size_t n, const int order[],
        double value[]))
UNSUPPORTED(fmi2CancelStep, (Component c))
UNSUPPORTED(fmi2GetStatus, (Component c, int kind, Status* value))
UNSUPPORTED(fmi2GetRealStatus, (Component c, int kind, double* value))
UNSUPPORTED(fmi2GetIntegerStatus, (Component c, int kind, int* value))
UNSUPPORTED(fmi2GetBooleanStatus, (Component c, int kind, int* value))
UNSUPPORTED(fmi2GetStringStatus, (Component c, int kind, String* value))
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic pop
#endif
