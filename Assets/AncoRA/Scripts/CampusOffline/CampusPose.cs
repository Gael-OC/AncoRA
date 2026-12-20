using System;
using UnityEngine;

namespace AncorRA.AR
{
    [Serializable]
    public sealed class CampusRegistration
    {
        public int version;
        public float scale;
        public float[] map_to_campus_rotation;
        public float[] map_to_campus_translation;
        public double latitude;
        public double longitude;

        public bool Valid
        {
            get
            {
                if (version != 1 || scale != 1 || map_to_campus_rotation?.Length != 9 ||
                    map_to_campus_translation?.Length != 3)
                    return false;
                return CampusPose.Orthogonal(MapToCampus, -1f);
            }
        }

        public Matrix4x4 MapToCampus
        {
            get
            {
                var matrix = Matrix4x4.identity;
                for (int row = 0; row < 3; row++)
                {
                    for (int col = 0; col < 3; col++)
                        matrix[row, col] = map_to_campus_rotation[row * 3 + col];
                    matrix[row, 3] = map_to_campus_translation[row];
                }
                return matrix;
            }
        }
    }

    public static class CampusPose
    {
        public static bool Orthogonal(Matrix4x4 matrix, float determinant)
        {
            for (int i = 0; i < 16; i++)
                if (float.IsInfinity(matrix[i]) || float.IsNaN(matrix[i]))
                    return false;
            Vector3 x = matrix.GetColumn(0), y = matrix.GetColumn(1), z = matrix.GetColumn(2);
            return Mathf.Abs(x.sqrMagnitude - 1f) < .002f && Mathf.Abs(y.sqrMagnitude - 1f) < .002f &&
                Mathf.Abs(z.sqrMagnitude - 1f) < .002f && Mathf.Abs(Vector3.Dot(x, y)) < .002f &&
                Mathf.Abs(Vector3.Dot(x, z)) < .002f && Mathf.Abs(Vector3.Dot(y, z)) < .002f &&
                Mathf.Abs(Vector3.Dot(Vector3.Cross(x, y), z) - determinant) < .002f;
        }

        public static Pose FromArCore(float[] p)
        {
            // ARCore camera-to-session is OpenGL (right/up/back). Reflect Z in both local and world frames.
            return new Pose(new Vector3(p[4], p[5], -p[6]), new Quaternion(-p[0], -p[1], p[2], p[3]));
        }

        public const float MaxGravityErrorDegrees = 5f;

        // ARCore measures the world's vertical. Preserve the localized camera center while correcting pitch and roll.
        public static bool TryLevelCampus(Pose root, Vector3 opticalPosition, Vector3 worldUp, out Pose level, out float tilt)
        {
            level = default;
            tilt = Vector3.Angle(root.rotation * Vector3.up, worldUp);
            if (worldUp.sqrMagnitude < .9f || tilt > MaxGravityErrorDegrees)
                return false;
            var cameraInCampus = Quaternion.Inverse(root.rotation) * (opticalPosition - root.position);
            var forward = Vector3.ProjectOnPlane(root.rotation * Vector3.forward, worldUp);
            var yaw = Quaternion.LookRotation(forward, worldUp);
            level = new Pose(opticalPosition - yaw * cameraInCampus, yaw);
            return true;
        }

        public static bool TryCampusToWorld(float[] rowMajor, Matrix4x4 mapToCampus, Pose opticalInWorld, out Pose root)
        {
            root = default;
            if (rowMajor?.Length != 16 || rowMajor[12] != 0 || rowMajor[13] != 0 ||
                rowMajor[14] != 0 || rowMajor[15] != 1)
                return false;
            var opticalFromMap = Matrix4x4.identity;
            for (int row = 0; row < 3; row++)
                for (int col = 0; col < 4; col++)
                    opticalFromMap[row, col] = rowMajor[row * 4 + col];
            if (!Orthogonal(opticalFromMap, 1f))
                return false;
            // Unity optical camera basis (right/up/forward) -> OpenCV (right/down/forward).
            var opticalToCv = Matrix4x4.Scale(new Vector3(1f, -1f, 1f));
            var campusFromOptical = mapToCampus * opticalFromMap.inverse * opticalToCv;
            var worldFromOptical = Matrix4x4.TRS(opticalInWorld.position, opticalInWorld.rotation, Vector3.one);
            var worldFromCampus = worldFromOptical * campusFromOptical.inverse;
            if (!Orthogonal(worldFromCampus, 1f))
                return false;
            root = new Pose(worldFromCampus.GetColumn(3),
                Quaternion.LookRotation(worldFromCampus.GetColumn(2), worldFromCampus.GetColumn(1)));
            return true;
        }
    }

    public static class CampusOpticalFrame
    {
        public const float RecoveryZoom = 4f / 3f;

        public static RectInt FrameBounds(int width, int height, int outputWidth, int outputHeight, bool crop, float zoom = 1f)
        {
            float sx = (float)outputWidth / width, sy = (float)outputHeight / height;
            float scale = (crop ? Mathf.Max(sx, sy) : Mathf.Min(sx, sy)) * zoom;
            int usedWidth = Mathf.RoundToInt(width * scale);
            int usedHeight = Mathf.RoundToInt(height * scale);
            return new RectInt((outputWidth - usedWidth) / 2, (outputHeight - usedHeight) / 2, usedWidth, usedHeight);
        }

        public static Vector2 ToFrame(Vector2 pixel, int width, int height, RectInt bounds) =>
            new((pixel.x + .5f) * bounds.width / width - .5f + bounds.x,
                (pixel.y + .5f) * bounds.height / height - .5f + bounds.y);

        public static int UprightQuarter(Quaternion camera, Vector3 gravityUp)
        {
            Vector3 localUp = Quaternion.Inverse(camera) * gravityUp;
            if (Mathf.Abs(localUp.y) >= Mathf.Abs(localUp.x))
                return localUp.y >= 0f ? 0 : 2;
            return localUp.x >= 0f ? 3 : 1;
        }

        public static Vector2 FromRaw(Vector2 pixel, int width, int height, int clockwiseQuarter) =>
            clockwiseQuarter switch
            {
                1 => new Vector2(height - 1 - pixel.y, pixel.x),
                2 => new Vector2(width - 1 - pixel.x, height - 1 - pixel.y),
                3 => new Vector2(pixel.y, width - 1 - pixel.x),
                _ => pixel
            };
    }

    public sealed class CampusCorrection
    {
        public bool HasPose { get; private set; }
        public bool AwaitingConfirmation => pendingTime != float.NegativeInfinity;
        public Pose Target { get; private set; }
        Pose pending;
        float pendingTime = float.NegativeInfinity;
        string pendingSector;
        string targetSector;

        public void Reset()
        {
            HasPose = false;
            ClearPending();
            targetSector = null;
        }

        public void ClearPending() => pendingTime = float.NegativeInfinity;

        public bool TryAccept(Pose pose, Vector3 opticalPosition, float now, out string reason,
            bool weakObservation = false, string sector = null, float visibleDisplacement = 0f)
        {
            reason = "";
            if (!HasPose && weakObservation && !AgreesWithPending(pose, opticalPosition, now, 5f, sector))
            {
                reason = "La primera pose necesita otra observación concordante.";
                return false;
            }
            if (HasPose)
            {
                // Compare the displacement where the user stands, regardless of distance from the map origin.
                float meters = Displacement(Target, pose, opticalPosition);
                float angle = Quaternion.Angle(Target.rotation, pose.rotation);
                if (meters > 5f || angle > 25f || visibleDisplacement > 1.6f)
                {
                    reason = "Corrección fuera de rango. Usa Volver a localizar.";
                    ClearPending();
                    return false;
                }
                bool changesSector = !string.IsNullOrEmpty(targetSector) && sector != targetSector;
                if (changesSector && (meters > 1f || angle > 6f))
                {
                    reason = "El cambio de fachada desplazaría el campus. Apunta a esa fachada y usa Volver a localizar.";
                    ClearPending();
                    return false;
                }
                if ((weakObservation || meters > .40f || angle > 4f || visibleDisplacement > .75f) &&
                    !AgreesWithPending(pose, opticalPosition, now, 12f, sector))
                {
                    reason = "La corrección necesita otra pose concordante.";
                    return false;
                }
            }
            HasPose = true;
            Target = pose;
            targetSector = sector;
            ClearPending();
            return true;
        }

        public static float Displacement(Pose from, Pose to, Vector3 point)
        {
            Vector3 local = Quaternion.Inverse(from.rotation) * (point - from.position);
            return Vector3.Distance(to.position + to.rotation * local, point);
        }

        bool AgreesWithPending(Pose pose, Vector3 opticalPosition, float now, float window, string sector)
        {
            bool agrees = pendingSector == sector && now - pendingTime < window &&
                Quaternion.Angle(pending.rotation, pose.rotation) < 3f &&
                Displacement(pose, pending, opticalPosition) < .35f;
            pending = pose;
            pendingTime = now;
            pendingSector = sector;
            return agrees;
        }
    }
}
