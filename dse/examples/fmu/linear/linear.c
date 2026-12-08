// Copyright 2026 Robert Bosch GmbH
//
// SPDX-License-Identifier: Apache-2.0

#include <stddef.h>
#include <stdlib.h>
#include <string.h>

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

/* Value references 1..4 index the values: input, factor, offset, output. */
enum { INPUT = 1, FACTOR, OFFSET, OUTPUT };

typedef struct {
    double value[OUTPUT + 1];
    void (*freeMemory)(void*);
} Linear;

static void linear_reset(Linear* linear)
{
    linear->value[INPUT] = 0;
    linear->value[FACTOR] = 1;
    linear->value[OFFSET] = 0;
    linear->value[OUTPUT] = 0;
}

FMI_EXPORT String fmi2GetTypesPlatform(void)
{
    return "default";
}
FMI_EXPORT String fmi2GetVersion(void)
{
    return "2.0";
}

FMI_EXPORT Component fmi2Instantiate(String name, int type, String guid,
    String resource, const Callbacks* callbacks, int visible, int logging)
{
    (void)resource;
    (void)visible;
    (void)logging;
    if (!name || !guid ||
        strcmp(guid, "{71da084a-0998-4418-a29d-01af36a32568}") || type != 1 ||
        !callbacks || !callbacks->allocateMemory || !callbacks->freeMemory) {
        return NULL;
    }
    Linear* linear = callbacks->allocateMemory(1, sizeof(Linear));
    if (linear) {
        linear_reset(linear);
        linear->freeMemory = callbacks->freeMemory;
    }
    return linear;
}

FMI_EXPORT void fmi2FreeInstance(Component c)
{
    if (c) ((Linear*)c)->freeMemory(c);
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
    linear_reset(c);
    return OK;
}

FMI_EXPORT Status fmi2DoStep(
    Component c, double time, double step, int noSetState)
{
    (void)time;
    (void)noSetState;
    if (!c || step <= 0) return Error;
    double* v = ((Linear*)c)->value;

    /* Evaluate the linear function: output = input * factor + offset. */
    v[OUTPUT] = v[INPUT] * v[FACTOR] + v[OFFSET];
    return OK;
}

FMI_EXPORT Status fmi2GetReal(
    Component c, const ValueReference vr[], size_t n, double values[])
{
    if (!c || (n && (!vr || !values))) return Error;
    for (size_t i = 0; i < n; ++i) {
        if (vr[i] < INPUT || vr[i] > OUTPUT) return Error;
        values[i] = ((Linear*)c)->value[vr[i]];
    }
    return OK;
}

FMI_EXPORT Status fmi2SetReal(
    Component c, const ValueReference vr[], size_t n, const double values[])
{
    if (!c || (n && (!vr || !values))) return Error;
    for (size_t i = 0; i < n; ++i) {
        if (vr[i] < INPUT || vr[i] > OFFSET) return Error;
    }
    for (size_t i = 0; i < n; ++i) {
        ((Linear*)c)->value[vr[i]] = values[i];
    }
    return OK;
}

/* The remaining FMI entry points are unsupported by this Real-only FMU. */
#if defined(__GNUC__) || defined(__clang__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-parameter"
#endif
#define UNSUPPORTED(name, args)                                                \
    FMI_EXPORT Status name args                                                \
    {                                                                          \
        return Error;                                                          \
    }
UNSUPPORTED(
    fmi2GetInteger, (Component c, const ValueReference vr[], size_t n, int v[]))
UNSUPPORTED(fmi2SetInteger,
    (Component c, const ValueReference vr[], size_t n, const int v[]))
UNSUPPORTED(
    fmi2GetBoolean, (Component c, const ValueReference vr[], size_t n, int v[]))
UNSUPPORTED(fmi2SetBoolean,
    (Component c, const ValueReference vr[], size_t n, const int v[]))
UNSUPPORTED(fmi2GetString,
    (Component c, const ValueReference vr[], size_t n, String v[]))
UNSUPPORTED(fmi2SetString,
    (Component c, const ValueReference vr[], size_t n, const String v[]))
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
