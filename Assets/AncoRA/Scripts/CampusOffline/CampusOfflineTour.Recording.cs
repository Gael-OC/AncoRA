using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.XR.ARFoundation;

namespace AncorRA.AR
{
    public sealed partial class CampusOfflineTour
    {
        CampusWalkRecording recording, queryRecording;
        PaseoOcclusion recordingOcclusion;
        string lastWalk, lastAnchorSector = "";
        long latestCameraStamp, queryStamp;
        int attemptNumber, capturedAttemptNumber;
        float nextPhoto, burstUntil;
        bool photoRequested, exportingWalk;

        string WalkDirectory => Path.Combine(Application.persistentDataPath, "CampusRecorridos");
        public bool IsRecording => recording?.Active == true;
        public bool CanRecordWalk => PaseoDebug.Enabled && begun && !paused && !replayMode && !calibrating && !exportingWalk;
        public bool HasRecordedWalk => PaseoDebug.Enabled && lastWalk != null;
        public int RecordedPhotos => recording?.Frames ?? 0;
        public string WalkMessage { get; private set; } = "";

        void InitializeRecording()
        {
            try { lastWalk = CampusWalkRecording.Latest(WalkDirectory); }
            catch (Exception error) { Debug.LogException(error); }
            recordingOcclusion = arCamera.GetComponent<PaseoOcclusion>();
        }

        public bool StartRecording()
        {
            if (!CanRecordWalk || IsRecording || photoRequested || recording?.PendingWrite.IsCompleted == false) return false;
            try
            {
                float now = Time.realtimeSinceStartup;
                var entry = WalkState("inicio");
                entry.app = Application.version;
                entry.dispositivo = SystemInfo.deviceModel;
                entry.firma_campus = Calibration.Signature;
                entry.cajas = WalkBoxes();
                recording = new CampusWalkRecording(WalkDirectory, now, entry);
                // The previous recording may still be encoding the old buffer.
                walkPixels = null;
                lastWalk = recording.DirectoryPath;
                attemptNumber = 0;
                nextPhoto = now;
                burstUntil = now;
                WalkMessage = "Grabando recorrido.";
                return true;
            }
            catch (Exception error)
            {
                WalkMessage = $"No se pudo iniciar el recorrido. {error.Message}";
                Debug.LogException(error);
                return false;
            }
        }

        public void StopRecording(string why = "Grabación guardada.")
        {
            if (!IsRecording) return;
            WalkMessage = why;
            try
            {
                var entry = WalkState("fin");
                entry.motivo = why;
                recording.Stop(entry, Time.realtimeSinceStartup);
            }
            catch (Exception error)
            {
                WalkMessage = $"Grabación detenida. {error.Message}";
                Debug.LogException(error);
            }
        }

        public async void ShareWalk()
        {
            if (exportingWalk || IsRecording || lastWalk == null) return;
            exportingWalk = true;
            string directory = lastWalk;
            WalkMessage = "Preparando ZIP del recorrido…";
            try
            {
                // A failed frame leaves the previously committed frames and events available for export.
                if (recording != null)
                {
                    try { await recording.PendingWrite; }
                    catch (Exception error) { Debug.LogException(error); }
                }
                string zip = Path.Combine(CampusBoxCalibration.ExportDirectory(), $"AncoRA-{Path.GetFileName(directory)}.zip");
                await Task.Run(() =>
                {
                    if (!File.Exists(zip)) CampusWalkRecording.Export(directory, zip);
                });
                CampusBoxCalibration.Share(zip, "Compartir recorrido AncoRA");
                WalkMessage = $"ZIP listo · {new FileInfo(zip).Length / 1048576f:F1} MB.";
            }
            catch (Exception error)
            {
                WalkMessage = $"No se pudo compartir el recorrido. {error.Message}";
                Debug.LogException(error);
            }
            finally { exportingWalk = false; }
        }

        CampusWalkEntry WalkState(string kind) => new()
        {
            tipo = kind,
            sesion_ar = generation,
            tracking = ARSession.state.ToString(),
            estado = State,
            motivo = reason,
            alineado = Aligned,
            edificio_inicial = firstSector,
            edificio_ancla = lastAnchorSector,
            inclinacion_grados = verticalError,
            campus_world = AsRows(campusRoot.localToWorldMatrix),
            objetivo_world = Aligned ? PoseRows(anchor.Target) : null,
        };

        static float[] PoseRows(Pose pose) => AsRows(Matrix4x4.TRS(pose.position, pose.rotation, Vector3.one));

        CampusWalkBox[] WalkBoxes()
        {
            var boxes = new CampusWalkBox[buildings.Length];
            for (int i = 0; i < boxes.Length; i++)
            {
                var building = buildings[i];
                boxes[i] = new CampusWalkBox
                {
                    caja = CampusBoxValues.Read(building), visible = building.Box.IsVisible,
                    secciones_normalizadas = building.Box.Sections.ToArray(),
                };
            }
            return boxes;
        }

        void RecordingError(Exception error)
        {
            Debug.LogException(error);
            StopRecording($"Grabación detenida. {error.Message}");
        }

        void RecordBoundary(string kind)
        {
            if (!IsRecording) return;
            try { recording.Write(WalkState(kind), Time.realtimeSinceStartup); }
            catch (Exception error) { RecordingError(error); }
        }

        void RecordQuery(Pose cameraPose)
        {
            queryRecording = IsRecording ? recording : null;
            if (queryRecording == null) return;
            try
            {
                var entry = WalkState("consulta");
                entry.intento = capturedAttemptNumber = ++attemptNumber;
                entry.sensor_ns = queryStamp = capturedStamp;
                entry.encuadre = AttemptName(capturedAttempt);
                entry.camara_world = PoseRows(cameraPose);
                entry.intrinsecos = intrinsics;
                var bounds = capture.ImageBounds;
                entry.limites_imagen = new[] { bounds.x, bounds.y, bounds.width, bounds.height };
                entry.ancho = CampusCamera.Width;
                entry.alto = CampusCamera.Height;
                recording.SaveQuery(entry, Time.realtimeSinceStartup, gray);
            }
            catch (Exception error) { RecordingError(error); }
        }

        void RecordDiscardedAttempt()
        {
            if (!IsRecording || queryRecording != recording) return;
            try
            {
                var entry = WalkState("intento_descartado");
                entry.intento = capturedAttemptNumber;
                entry.sensor_ns = queryStamp;
                entry.motivo = "La sesión o el seguimiento cambiaron antes de aplicar el resultado.";
                recording.Write(entry, Time.realtimeSinceStartup);
            }
            catch (Exception error) { RecordingError(error); }
        }

        void RecordAttemptResult(CampusResult result, Pose proposed, bool valid, bool applied,
            float visibleDisplacement, float now)
        {
            if (!IsRecording || queryRecording != recording) return;
            try
            {
                var entry = WalkState("resultado");
                entry.intento = capturedAttemptNumber;
                entry.sensor_ns = queryStamp;
                entry.resultado = result;
                entry.aplicado = applied;
                entry.max_desplazamiento_cajas_visibles_m = visibleDisplacement;
                entry.propuesta_world = valid ? PoseRows(proposed) : null;
                recording.Write(entry, now);
                if (applied)
                {
                    nextPhoto = now;
                    burstUntil = now + 1f;
                }
            }
            catch (Exception error) { RecordingError(error); }
        }

        void UpdateRecording(float now)
        {
            if (!IsRecording) return;
            if (recording.PendingWrite.IsFaulted)
            {
                RecordingError(recording.PendingWrite.Exception.GetBaseException());
                return;
            }
            if (recording.ReachedLimit(now))
            {
                StopRecording("Grabación guardada al alcanzar el límite de la sesión.");
                return;
            }
            if (now < nextPhoto || photoRequested || !recording.ReadyForFrame) return;
            nextPhoto = now + (now < burstUntil ? .25f : CampusWalkRecording.Interval);
            photoRequested = true;
            StartCoroutine(CaptureWalkFrame(recording));
        }

        IEnumerator CaptureWalkFrame(CampusWalkRecording owner)
        {
            yield return new WaitForEndOfFrame();
            photoRequested = false;
            if (!owner.Active || recording != owner) yield break;
            try
            {
                var entry = WalkState("foto");
                entry.intento = attemptNumber;
                entry.sensor_ns = latestCameraStamp;
                entry.epoca = PaseoEpochs.Key(epoch);
                entry.oclusion = recordingOcclusion?.Status;
                entry.camara_world = AsRows(arCamera.transform.localToWorldMatrix);
                entry.proyeccion = AsRows(arCamera.projectionMatrix);
                entry.cajas = WalkBoxes();
                var encode = CaptureWalkScreen(80, out entry.ancho, out entry.alto);
                owner.SaveFrame(entry, Time.realtimeSinceStartup, encode);
            }
            catch (Exception error) { RecordingError(error); }
        }

        // Reused from frame to frame: a new capture only starts once the previous one has been written.
        byte[] walkPixels;

        // Reading the screen must happen here; compressing it is most of the work and goes with the file write.
        Func<byte[]> CaptureWalkScreen(int quality, out int width, out int height)
        {
            width = Screen.width;
            height = Screen.height;
            var photo = ReadScreen(width, height);
            try
            {
                var data = photo.GetRawTextureData<byte>();
                if (walkPixels?.Length != data.Length) walkPixels = new byte[data.Length];
                data.CopyTo(walkPixels);
                var pixels = walkPixels;
                var format = photo.graphicsFormat;
                uint w = (uint)width, h = (uint)height;
                return () => ImageConversion.EncodeArrayToJPG(pixels, format, w, h, 0, quality);
            }
            finally { Destroy(photo); }
        }

        static byte[] CaptureScreenJpeg(int quality, out int width, out int height)
        {
            width = Screen.width;
            height = Screen.height;
            var photo = ReadScreen(width, height);
            try { return photo.EncodeToJPG(quality); }
            finally { Destroy(photo); }
        }

        static Texture2D ReadScreen(int width, int height)
        {
            var previous = RenderTexture.active;
            try
            {
                RenderTexture.active = null;
                var photo = new Texture2D(width, height, TextureFormat.RGB24, false);
                photo.ReadPixels(new Rect(0, 0, width, height), 0, 0, false);
                return photo;
            }
            finally { RenderTexture.active = previous; }
        }
    }
}
