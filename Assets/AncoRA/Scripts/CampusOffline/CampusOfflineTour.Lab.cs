#if (UNITY_EDITOR || DEVELOPMENT_BUILD) && !ANCORA_CAPTURE
using System;
using System.IO;
using System.Threading.Tasks;
using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>A recorded localization picture that the performance lab feeds to the engine instead of the camera.</summary>
    [Serializable]
    public sealed class CampusLabQuery
    {
        public string file;
        public float[] k;
        public int[] bounds;
        public int profile;
        /// <summary>Camera of the picture in the campus frame, row-major 4×4.</summary>
        public float[] camera;
        [NonSerialized] public byte[] pixels;
    }

    // DEV only: what the performance lab needs from the tour. Without a lab none of this changes the walk.
    public sealed partial class CampusOfflineTour
    {
        CampusLabQuery[] labQueries;
        int labNext;

        internal bool LabMode { get; private set; }
        internal bool LabLocalizes { get; set; } = true;
        internal int LabAttempts { get; private set; }
        internal int LabAccepted { get; private set; }
        internal float LabTotalMs { get; private set; }
        internal float LabExtractMs { get; private set; }
        internal float LabMatchMs { get; private set; }
        internal float LabPoseMs { get; private set; }

        internal void LabStart(CampusLabQuery[] queries)
        {
            LabMode = true;
            labQueries = queries;
            labNext = 0;
        }

        internal void LabStop()
        {
            LabMode = false;
            LabLocalizes = true;
            labQueries = null;
            ResetSearch();
        }

        internal string LabLastWalk => lastWalk;

        /// <summary>Removes the walk the lab has just recorded, so the team's last walk stays the one to share.</summary>
        internal void LabDiscardRecording(string previous)
        {
            if (recording == null || IsRecording || lastWalk == null || lastWalk == previous) return;
            string directory = lastWalk;
            lastWalk = previous;
            recording.PendingWrite.ContinueWith(_ => Directory.Delete(directory, true));
        }

        internal void LabResetCounters() => (LabAttempts, LabAccepted, LabTotalMs, LabExtractMs, LabMatchMs, LabPoseMs) =
            (0, 0, 0f, 0f, 0f, 0f);

        /// <summary>Puts the campus so that the camera sees it as <paramref name="campusCamera"/> saw it.</summary>
        internal void LabPlace(Matrix4x4 campusCamera)
        {
            var world = arCamera.transform.localToWorldMatrix * campusCamera.inverse;
            var pose = new Pose(world.GetColumn(3), world.rotation);
            bool was = anchor.HasPose;
            anchor.Place(pose);
            if (was) return;
            campusRoot.SetPositionAndRotation(pose.position, pose.rotation);
            Show(true);
            LoadNearbyModels();
        }

        /// <summary>Forgets the campus so that the engine searches as it does before the first fix.</summary>
        internal void LabForget() => ResetSearch("laboratorio");
        /// <summary>The phone stands still in the lab; this measures the cadence of someone walking.</summary>
        internal void LabIgnoreStillness() => stillUntil = 0f;

        void LabRecord(CampusResult result)
        {
            last = result;
            LabAttempts++;
            if (result.accepted) LabAccepted++;
            LabTotalMs += result.total_ms;
            LabExtractMs += result.extract_ms;
            LabMatchMs += result.match_ms;
            LabPoseMs += result.pose_ms;
            reason = result.reason ?? "";
        }

        /// <summary>Replaces the camera picture just read with the next recorded one, and its hints.</summary>
        CampusLabQuery LabNextQuery()
        {
            if (labQueries == null || labQueries.Length == 0) return null;
            var query = labQueries[labNext++ % labQueries.Length];
            Array.Copy(query.pixels, gray, gray.Length);
            Array.Copy(query.k, intrinsics, 4);
            Array.Fill(hints, double.NaN);
            if (anchor.HasPose) LabHints(query, hints);
            return query;
        }

        void LabHints(CampusLabQuery query, double[] target)
        {
            if (query.camera == null || query.camera.Length != 16) return;
            // Hints the field would have given for that picture: position, three axes and the field of view.
            var camera = new Matrix4x4();
            for (int r = 0; r < 4; r++)
                for (int c = 0; c < 4; c++)
                    camera[r, c] = query.camera[r * 4 + c];
            var enu = registration.MapToCampus.inverse;
            Vector3 position = enu.MultiplyPoint3x4(camera.GetColumn(3));
            Vector3 ray = enu.MultiplyVector(camera.GetColumn(2));
            Vector3 right = enu.MultiplyVector(camera.GetColumn(0));
            Vector3 up = enu.MultiplyVector(camera.GetColumn(1));
            for (int i = 0; i < 3; i++)
            {
                target[4 + i] = position[i];
                target[7 + i] = ray[i];
                target[10 + i] = right[i];
                target[13 + i] = up[i];
            }
            var b = query.bounds;
            target[16] = (query.k[2] - b[0]) / query.k[0];
            target[17] = (b[0] + b[2] - query.k[2]) / query.k[0];
            target[18] = (query.k[3] - b[1]) / query.k[1];
            target[19] = (b[1] + b[3] - query.k[3]) / query.k[1];
        }

        /// <summary>Runs the engine on a recorded picture, with no camera or tracking; null when there is no engine.</summary>
        internal Task<string> LabSolve(CampusLabQuery query)
        {
#if UNITY_ANDROID && !UNITY_EDITOR
            if (registration?.Valid != true || !EnsureEngine()) return null;
            var worker = engine;
            var around = new double[hints.Length];
            Array.Fill(around, double.NaN);
            LabHints(query, around);
            var b = query.bounds;
            return Task.Run(() =>
            {
                AndroidJNI.AttachCurrentThread();
                try { return worker.Call<string>("solve", query.pixels, query.k, around, query.profile, b[0], b[1], b[2], b[3]); }
                finally { AndroidJNI.DetachCurrentThread(); }
            });
#else
            return null;
#endif
        }

#if UNITY_ANDROID && !UNITY_EDITOR
        void LabStartAttempt(float before, CampusLabQuery query)
        {
            if (!anchor.HasPose) state = "Buscando";
            fixtureAttempt = false;
            started = before;
            var worker = engine;
            var b = query.bounds;
            int profile = query.profile;
            work = Task.Run(() =>
            {
                AndroidJNI.AttachCurrentThread();
                try { return worker.Call<string>("solve", gray, intrinsics, hints, profile, b[0], b[1], b[2], b[3]); }
                finally { AndroidJNI.DetachCurrentThread(); }
            });
        }
#endif

        public static CampusLabQuery[] LoadLabQueries(string folder, CampusLabQuery[] queries)
        {
            foreach (var query in queries)
            {
                query.pixels = File.ReadAllBytes(Path.Combine(folder, query.file));
                if (query.pixels.Length != CampusCamera.Width * CampusCamera.Height)
                    throw new InvalidDataException($"Consulta de laboratorio con tamaño distinto: {query.file}.");
            }
            return queries;
        }
    }
}
#endif
