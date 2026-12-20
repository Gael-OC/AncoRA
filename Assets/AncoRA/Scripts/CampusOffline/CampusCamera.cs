using System;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace AncorRA.AR
{
    internal sealed class CampusCamera
    {
        public const int Width = 640;
        public const int Height = 480;
        readonly float[] nativePose = new float[7];
        public RectInt ImageBounds { get; private set; }
        public bool HasAlternateFraming { get; private set; }
        public bool HasZoomFraming { get; private set; }

#if UNITY_ANDROID && !UNITY_EDITOR
        // See the versioned structs in the ARCore XR plugin's UnityXRNativePtrs.h.
        [StructLayout(LayoutKind.Sequential)]
        struct NativePtr { public int version; public IntPtr handle; }

        const string ArCore = "arcore_sdk_c";
        [DllImport(ArCore)] static extern void ArFrame_getTimestamp(IntPtr session, IntPtr frame, out long timestamp);
        [DllImport(ArCore)] static extern void ArFrame_acquireCamera(IntPtr session, IntPtr frame, out IntPtr camera);
        [DllImport(ArCore)] static extern void ArCamera_release(IntPtr camera);
        [DllImport(ArCore)] static extern void ArPose_create(IntPtr session, IntPtr raw, out IntPtr pose);
        [DllImport(ArCore)] static extern void ArPose_destroy(IntPtr pose);
        [DllImport(ArCore)] static extern void ArCamera_getPose(IntPtr session, IntPtr camera, IntPtr pose);
        [DllImport(ArCore)] static extern void ArPose_getPoseRaw(IntPtr session, IntPtr pose, [Out] float[] raw);

        public static IntPtr NativeSession(ARSession session)
        {
            IntPtr pointer = session.subsystem?.nativePtr ?? IntPtr.Zero;
            if (pointer == IntPtr.Zero) return IntPtr.Zero;
            var native = Marshal.PtrToStructure<NativePtr>(pointer);
            return native.version == 1 ? native.handle : IntPtr.Zero;
        }
#endif

        public bool TryRead(ARCameraManager manager, ARSession session, Camera camera, Transform origin,
            long stamp, byte[] gray, float[] K, out Pose world, out IntPtr identity, bool crop = false, bool zoom = false)
        {
            identity = IntPtr.Zero;
            world = default;
#if UNITY_ANDROID && !UNITY_EDITOR
            var nativeSession = NativeSession(session);
            if (nativeSession == IntPtr.Zero ||
                !manager.subsystem.TryGetLatestFrame(new XRCameraParams
                {
                    zNear = camera.nearClipPlane, zFar = camera.farClipPlane,
                    screenWidth = Screen.width, screenHeight = Screen.height, screenOrientation = Screen.orientation
                }, out var frame) || frame.nativePtr == IntPtr.Zero ||
                !manager.TryGetIntrinsics(out var intrinsics) || !manager.TryAcquireLatestCpuImage(out var image))
                return false;
            using (image)
            {
                var f = Marshal.PtrToStructure<NativePtr>(frame.nativePtr);
                if (f.version != 1 || f.handle == IntPtr.Zero ||
                    image.width != intrinsics.resolution.x || image.height != intrinsics.resolution.y)
                    return false;
                ArFrame_getTimestamp(nativeSession, f.handle, out long nativeStamp);
                if (stamp <= 0 || stamp != nativeStamp || Math.Abs(image.timestamp * 1e9 - nativeStamp) > 1e5)
                    return false;
                ArFrame_acquireCamera(nativeSession, f.handle, out var nativeCamera);
                if (nativeCamera == IntPtr.Zero)
                    return false;
                try
                {
                    ArPose_create(nativeSession, IntPtr.Zero, out var pose);
                    try
                    {
                        ArCamera_getPose(nativeSession, nativeCamera, pose);
                        ArPose_getPoseRaw(nativeSession, pose, nativePose);
                    }
                    finally { ArPose_destroy(pose); }
                }
                finally { ArCamera_release(nativeCamera); }
                var physical = CampusPose.FromArCore(nativePose);
                var rotation = origin.rotation * physical.rotation;
                int quarter = CampusOpticalFrame.UprightQuarter(rotation, origin.up);
                // Solve PnP in the same upright optical frame used to describe the image.
                world = new Pose(origin.TransformPoint(physical.position),
                    rotation * Quaternion.AngleAxis(quarter * 90f, Vector3.forward));
                identity = nativeSession;

                bool swapped = (quarter & 1) != 0;
                int inputWidth = swapped ? image.height : image.width;
                int inputHeight = swapped ? image.width : image.height;
                var full = CampusOpticalFrame.FrameBounds(inputWidth, inputHeight, Width, Height, false);
                var cropped = CampusOpticalFrame.FrameBounds(inputWidth, inputHeight, Width, Height, true);
                var zoomed = CampusOpticalFrame.FrameBounds(inputWidth, inputHeight, Width, Height, false,
                    CampusOpticalFrame.RecoveryZoom);
                var bounds = zoom ? zoomed : crop ? cropped : full;
                int left = Mathf.Max(0, bounds.xMin), top = Mathf.Max(0, bounds.yMin);
                int right = Mathf.Min(Width, bounds.xMax), bottom = Mathf.Min(Height, bounds.yMax);
                ImageBounds = new RectInt(left, top, right - left, bottom - top);
                HasAlternateFraming = full != cropped;
                HasZoomFraming = zoomed != cropped && zoomed != full;
                float sx = (float)bounds.width / inputWidth, sy = (float)bounds.height / inputHeight;
                var principal = CampusOpticalFrame.FromRaw(intrinsics.principalPoint, image.width, image.height, quarter);
                K[0] = (swapped ? intrinsics.focalLength.y : intrinsics.focalLength.x) * sx;
                K[1] = (swapped ? intrinsics.focalLength.x : intrinsics.focalLength.y) * sy;
                var framedPrincipal = CampusOpticalFrame.ToFrame(principal, inputWidth, inputHeight, bounds);
                K[2] = framedPrincipal.x;
                K[3] = framedPrincipal.y;

                var plane = image.GetPlane(0);
                var data = plane.data;
                int stride = plane.rowStride, step = plane.pixelStride;
                if (stride <= 0 || step <= 0 || data.Length <= (image.height - 1) * stride + (image.width - 1) * step)
                    return false;
                if (ImageBounds.width != Width || ImageBounds.height != Height)
                    Array.Fill(gray, (byte)114);
                int inverseQuarter = (4 - quarter) % 4;
                for (int y = top; y < bottom; y++)
                {
                    float v = Mathf.Clamp((y - bounds.y + .5f) / sy - .5f, 0, inputHeight - 1);
                    int row = y * Width;
                    for (int x = left; x < right; x++)
                    {
                        float u = Mathf.Clamp((x - bounds.x + .5f) / sx - .5f, 0, inputWidth - 1);
                        var source = CampusOpticalFrame.FromRaw(new Vector2(u, v), inputWidth, inputHeight, inverseQuarter);
                        int first = (int)source.x, second = Mathf.Min(first + 1, image.width - 1);
                        int upper = (int)source.y, lower = Mathf.Min(upper + 1, image.height - 1);
                        float dx = source.x - first, dy = source.y - upper;
                        float a = Mathf.Lerp(data[upper * stride + first * step], data[upper * stride + second * step], dx);
                        float b = Mathf.Lerp(data[lower * stride + first * step], data[lower * stride + second * step], dx);
                        gray[row + x] = (byte)Mathf.RoundToInt(Mathf.Lerp(a, b, dy));
                    }
                }
                return true;
            }
#else
            return false;
#endif
        }
    }
}
