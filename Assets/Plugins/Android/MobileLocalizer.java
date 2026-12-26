package cl.ancora.campus;

import ai.onnxruntime.OnnxTensor;
import ai.onnxruntime.OrtEnvironment;
import ai.onnxruntime.OrtSession;
import android.app.Activity;
import android.content.Context;
import android.content.res.AssetManager;
import android.hardware.GeomagneticField;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import org.json.JSONArray;
import org.json.JSONObject;
import org.opencv.calib3d.Calib3d;
import org.opencv.core.Core;
import org.opencv.core.CvType;
import org.opencv.core.DMatch;
import org.opencv.core.Mat;
import org.opencv.core.MatOfDouble;
import org.opencv.core.MatOfPoint2f;
import org.opencv.core.MatOfPoint3f;
import org.opencv.core.Point;
import org.opencv.core.Point3;
import org.opencv.imgproc.Imgproc;
import org.opencv.imgproc.CLAHE;
import org.opencv.core.MatOfInt;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.nio.LongBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;

/** A single worker owns the ORT session, candidate packages and all OpenCV allocations. */
public final class MobileLocalizer implements AutoCloseable {
    private static final String ROOT = "CampusOffline/";
    private static final int W = 640, H = 480, DIM = 64, TOP = 1800, WORDS = 16;
    private static final int SUPPORT = 60;
    // Query rows compared at once, to bound the memory of the similarity table (rows × map points).
    private static final int CHUNK = 256;
    // Map points read per query point. The ratio test compares the nearest against the first of them that lies
    // somewhere else: with photos from several days the same detail is often in the map more than once.
    private static final int NEIGHBOURS = 8;
    private static final float SAME_SPOT = .15f; // metres
    // The two-node ONNX matching model (MatMul, TopK), written by Tools/LocalizacionOffline/generar_emparejador.py.
    private static final String PAIRING_MODEL =
        "CAg6gwIKIgoIY29uc3VsdGEKBG1hcGESCHBhcmVjaWRvIgZNYXRNdWwKUQoIcGFyZWNpZG8KAWsSB21lam9yZXMSB2luZGljZXMi" +
        "BFRvcEsqCwoEYXhpcxgBoAECKg4KB2xhcmdlc3QYAaABAioNCgZzb3J0ZWQYAaABAhIJZW1wYXJlamFyKhEIARAHQgFrSggIAAAA" +
        "AAAAAFobCghjb25zdWx0YRIPCg0IARIJCgMSAXEKAghAWhcKBG1hcGESDwoNCAESCQoCCEAKAxIBdGIaCgdtZWpvcmVzEg8KDQgB" +
        "EgkKAxIBcQoCCAhiGgoHaW5kaWNlcxIPCg0IBxIJCgMSAXEKAggIQgQKABAN";
    private final AssetManager assets;
    private final SensorManager sensors;
    private final Sensor rotation;
    private volatile Heading heading;
    private final float[] rotationMatrix = new float[9];
    private final FloatBuffer input = ByteBuffer.allocateDirect(W * H * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
    private final float[] scores = new float[W * H];
    private final float[] probabilities = new float[W * H];
    private final float[] reliability = new float[W * H / 64];
    private final float[] dense = new float[W * H / 64 * DIM];
    private final List<Sector> sectors = new ArrayList<>();
    private final List<View> views = new ArrayList<>();
    private Sector lateralTeologia;
    private CLAHE contrast;
    private final byte[] enhanced = new byte[W * H];
    private static final byte[] BRIGHT_SCENE_LUT = brightSceneLut();
    private final float[][] centers = new float[WORDS][DIM];
    private final float[] centerNorm = new float[WORDS];
    private final OrtEnvironment ort = OrtEnvironment.getEnvironment();
    private OrtSession extractor;
    private OrtSession pairing;
    private final FloatBuffer chunk = ByteBuffer.allocateDirect(CHUNK * DIM * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
    private final LinkedHashMap<String, Pack> cache = new LinkedHashMap<>(4, .75f, true);

    public MobileLocalizer(Activity activity) {
        assets = activity.getAssets();
        sensors = (SensorManager) activity.getSystemService(Context.SENSOR_SERVICE);
        rotation = sensors.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR);
    }

    private static final class Heading {
        final long stamp;
        final double radians;
        Heading(long stamp, double radians) { this.stamp = stamp; this.radians = radians; }
    }

    private final SensorEventListener compass = new SensorEventListener() {
        @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {
            if (accuracy < SensorManager.SENSOR_STATUS_ACCURACY_MEDIUM) heading = null;
        }

        @Override public void onSensorChanged(SensorEvent event) {
            if (event.accuracy < SensorManager.SENSOR_STATUS_ACCURACY_MEDIUM ||
                event.values.length < 5 || event.values[4] < 0 || event.values[4] > .30f) {
                heading = null;
                return;
            }
            SensorManager.getRotationMatrixFromVector(rotationMatrix, event.values);
            double east = -rotationMatrix[2], north = -rotationMatrix[5];
            if (Math.hypot(east, north) < .6) {
                heading = null;
                return;
            }
            Heading previous = heading;
            if (previous == null || previous.stamp < event.timestamp)
                heading = new Heading(event.timestamp, Math.atan2(east, north));
        }
    };

    public void enableHeading(boolean enabled) {
        heading = null;
        sensors.unregisterListener(compass);
        if (enabled && rotation != null)
            sensors.registerListener(compass, rotation, SensorManager.SENSOR_DELAY_UI, new Handler(Looper.getMainLooper()));
    }

    // The camera optical ray expressed in true east/north, only when declination can be computed.
    public double bearing(double lat, double lon, double altitude) {
        Heading h = heading;
        if (h == null || SystemClock.elapsedRealtimeNanos() - h.stamp > 700_000_000L)
            return Double.NaN;
        GeomagneticField field = new GeomagneticField((float) lat, (float) lon, (float) altitude, System.currentTimeMillis());
        return h.radians + Math.toRadians(field.getDeclination());
    }

    private static final class Sector {
        String id, file, sha;
        int count;
        double[] center;
        double score;
    }

    private static final class Matches {
        final List<DMatch> strict, recovery;
        Matches(List<DMatch> strict, List<DMatch> recovery) {
            this.strict = strict;
            this.recovery = recovery;
        }
    }

    private static final class View {
        Sector sector;
        double[] center, forward;
        float[] signature;
    }

    private static final class Pack implements AutoCloseable {
        final float[] xyz;
        /** The descriptors by column, [64, points], as the matching model reads them. */
        final OnnxTensor desc;
        Pack(float[] xyz, OnnxTensor desc) { this.xyz = xyz; this.desc = desc; }
        @Override public void close() { desc.close(); }
    }

    // OpenCV's Android Mat is not AutoCloseable. Release all wrappers on every exit.
    private static final class Mats implements AutoCloseable {
        final List<Mat> mats = new ArrayList<>();
        <T extends Mat> T add(T mat) { mats.add(mat); return mat; }
        @Override public void close() { for (Mat m : mats) m.release(); }
    }

    private static final class Features {
        Point[] xy;
        float[] desc;
    }

    private static final class Pose {
        Sector sector;
        String method = "general";
        double[] matrix, center, support;
        int inliers, pairs;
        double coverage, median;
    }

    private byte[] load(String name) throws Exception {
        try (InputStream in = assets.open(ROOT + name); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] block = new byte[65536];
            int n;
            while ((n = in.read(block)) >= 0) out.write(block, 0, n);
            return out.toByteArray();
        }
    }

    private static String sha(byte[] data) throws Exception {
        byte[] hash = MessageDigest.getInstance("SHA-256").digest(data);
        StringBuilder s = new StringBuilder(64);
        for (byte b : hash) s.append(Character.forDigit((b >>> 4) & 15, 16)).append(Character.forDigit(b & 15, 16));
        return s.toString();
    }

    private void initialize() throws Exception {
        if (extractor != null) return;
        ort.setTelemetry(false);
        sectors.clear();
        views.clear();
        System.loadLibrary("opencv_java4");
        Core.setNumThreads(2);
        JSONObject index = new JSONObject(new String(load("indice.json"), StandardCharsets.UTF_8));
        if (index.getInt("version") != 1 || index.getInt("width") != W || index.getInt("height") != H ||
            index.getInt("dimension") != DIM || index.getInt("top_k") != TOP)
            throw new IllegalArgumentException("Formato de mapa incompatible");
        JSONArray words = index.getJSONArray("centers");
        for (int i = 0; i < WORDS; i++) {
            centerNorm[i] = 0;
            for (int j = 0; j < DIM; j++) {
                float x = (float) words.getJSONArray(i).getDouble(j);
                centers[i][j] = x;
                centerNorm[i] += x * x / 2f;
            }
        }
        Map<String, Sector> ids = new LinkedHashMap<>();
        JSONArray entries = index.getJSONArray("sectors");
        for (int i = 0; i < entries.length(); i++) {
            JSONObject entry = entries.getJSONObject(i);
            Sector s = new Sector();
            s.id = entry.getString("id");
            if (!s.id.matches("Teologia|X1|EIC|CienciasBasicas"))
                throw new IllegalArgumentException("Identificador de sector incompatible");
            s.file = s.id + ".bin";
            s.sha = entry.getString("sha256");
            s.count = entry.getInt("count");
            if (s.count < NEIGHBOURS || s.count > 30000) throw new IllegalArgumentException("Tamaño de paquete incompatible");
            s.center = vector(entry.getJSONArray("center"));
            sectors.add(s);
            ids.put(s.id, s);
        }
        JSONObject lateral = index.optJSONObject("teologia_lateral");
        if (lateral != null) {
            if (!ids.containsKey("Teologia")) throw new IllegalArgumentException("Falta el sector base de Teología.");
            Sector s = new Sector();
            s.id = "Teologia";
            s.file = "TeologiaLateral.bin";
            s.sha = lateral.getString("sha256");
            s.count = lateral.getInt("count");
            s.center = ids.get(s.id).center;
            if (s.count < NEIGHBOURS || s.count > 15000) throw new IllegalArgumentException("Recorte lateral incompatible.");
            lateralTeologia = s;
        }
        entries = index.getJSONArray("views");
        for (int i = 0; i < entries.length(); i++) {
            JSONObject entry = entries.getJSONObject(i);
            View v = new View();
            v.sector = ids.get(entry.getString("sector"));
            v.center = vector(entry.getJSONArray("center"));
            v.forward = vector(entry.getJSONArray("forward"));
            byte[] b = android.util.Base64.decode(entry.getString("signature"), android.util.Base64.DEFAULT);
            if (v.sector == null || b.length != WORDS * DIM) throw new IllegalArgumentException("Vista inválida");
            v.signature = new float[b.length];
            for (int j = 0; j < b.length; j++) v.signature[j] = b[j] / 127f;
            normalize(v.signature, 0, b.length);
            views.add(v);
        }
        byte[] model = load("xfeat.onnx");
        if (!sha(model).equals(index.getString("onnx_sha256"))) throw new IllegalArgumentException("Peso ONNX incompatible");
        try (OrtSession.SessionOptions options = new OrtSession.SessionOptions()) {
            options.setIntraOpNumThreads(2);
            options.setInterOpNumThreads(1);
            // Idle threads sleep instead of spinning until the next attempt.
            options.addConfigEntry("session.intra_op.allow_spinning", "0");
            extractor = ort.createSession(model, options);
            pairing = ort.createSession(android.util.Base64.decode(PAIRING_MODEL, android.util.Base64.DEFAULT), options);
        }
    }

    private static double[] vector(JSONArray entry) throws Exception {
        return new double[]{entry.getDouble(0), entry.getDouble(1), entry.getDouble(2)};
    }

    private static float dot(float[] a, int from, float[] b) {
        float sum = 0;
        for (int i = 0; i < b.length; i++) sum += a[from + i] * b[i];
        return sum;
    }

    private static void normalize(float[] a, int offset, int n) {
        float norm = 0;
        for (int i = offset; i < offset+n; i++) norm += a[i] * a[i];
        float s = 1f / Math.max(1e-12f, (float) Math.sqrt(norm));
        for (int i = offset; i < offset+n; i++) a[i] *= s;
    }

    private Features extract(byte[] image, int x, int y, int width, int height) throws Exception {
        if (image.length != W * H) throw new IllegalArgumentException("Tamaño de imagen");
        input.clear();
        for (byte p : image) input.put((p & 255) / 255f);
        input.flip();
        String name = extractor.getInputNames().iterator().next();
        try (OnnxTensor tensor = OnnxTensor.createTensor(ort, input, new long[]{1, 1, H, W});
             OrtSession.Result values = extractor.run(Collections.singletonMap(name, tensor))) {
            ((OnnxTensor) values.get("descriptores").get()).getFloatBuffer().get(dense);
            ((OnnxTensor) values.get("puntos").get()).getFloatBuffer().get(probabilities);
            ((OnnxTensor) values.get("fiabilidad").get()).getFloatBuffer().get(reliability);
        }
        Comparator<Integer> order = Comparator.comparingDouble((Integer i) -> -scores[i]).thenComparingInt(i -> i);
        PriorityQueue<Integer> top = new PriorityQueue<>(TOP, order.reversed());
        int stride = W / 8, rows = H / 8;
        // Keep the 5x5 maximum test away from artificial padding boundaries.
        int leftEdge = x + (x > 0 ? 2 : 0), rightEdge = x + width - (x + width < W ? 2 : 0);
        int topEdge = y + (y > 0 ? 2 : 0), bottomEdge = y + height - (y + height < H ? 2 : 0);
        for (int row = topEdge; row < bottomEdge; row++) {
            for (int col = leftEdge; col < rightEdge; col++) {
                int p = row * W + col;
                float score = probabilities[p];
                if (score < .05f || !localMaximum(col, row, score)) continue;
                scores[p] = score * reliability[(row / 8) * stride + col / 8];
                if (top.size() == TOP && order.compare(top.peek(), p) > 0) top.poll();
                if (top.size() < TOP) top.add(p);
            }
        }
        Integer[] pixels = top.toArray(new Integer[0]);
        Arrays.sort(pixels, order);
        Features f = new Features();
        f.xy = new Point[pixels.length];
        f.desc = new float[pixels.length * DIM];
        for (int i = 0; i < pixels.length; i++) {
            int col = pixels[i] % W, row = pixels[i] / W;
            f.xy[i] = new Point(col, row);
            double sx = Math.max(0, Math.min(stride-1, (col+.5)/8-.5));
            double sy = Math.max(0, Math.min(rows-1, (row+.5)/8-.5));
            int left = (int) sx, upper = (int) sy;
            int right = Math.min(left + 1, stride-1), lower = Math.min(upper + 1, rows-1);
            double dx = sx-left, dy = sy-upper;
            for (int c = 0; c < DIM; c++) {
                int start = c * stride * rows;
                double a = dense[start+upper*stride+left]*(1-dx) + dense[start+upper*stride+right]*dx;
                double b = dense[start+lower*stride+left]*(1-dx) + dense[start+lower*stride+right]*dx;
                f.desc[i*DIM+c] = (float) (a*(1-dy) + b*dy);
            }
            normalize(f.desc, i*DIM, DIM);
        }
        return f;
    }

    private boolean localMaximum(int x, int y, float score) {
        for (int j = Math.max(0, y-2); j <= Math.min(H-1, y+2); j++)
            for (int i = Math.max(0, x-2); i <= Math.min(W-1, x+2); i++)
                if (probabilities[j*W+i] > score) return false;
        return true;
    }

    private float[] signature(float[] desc) {
        float[] result = new float[WORDS * DIM];
        for (int start = 0; start < desc.length; start += DIM) {
            int best = 0;
            float score = Float.NEGATIVE_INFINITY;
            for (int c = 0; c < WORDS; c++) {
                float q = dot(desc, start, centers[c]) - centerNorm[c];
                if (q > score) { score = q; best = c; }
            }
            for (int i = 0; i < DIM; i++) result[best*DIM+i] += desc[start+i] - centers[best][i];
        }
        for (int c = 0; c < WORDS; c++) normalize(result, c*DIM, DIM);
        normalize(result, 0, result.length);
        return result;
    }

    private List<Sector> rank(float[] desc, double[] hints) {
        float[] query = signature(desc);
        List<Sector> ranked = new ArrayList<>(sectors);
        for (Sector s : ranked) s.score = -2;
        for (View v : views) {
            double score = dot(query, 0, v.signature);
            if (Double.isFinite(hints[0]))
                score -= .035 * Math.min(1., Math.hypot(v.center[0]-hints[0], v.center[1]-hints[1])/60.);
            if (Double.isFinite(hints[4])) {
                double[] toward = {v.sector.center[0]-hints[4], v.sector.center[1]-hints[5], v.sector.center[2]-hints[6]};
                double z = toward[0]*hints[7] + toward[1]*hints[8] + toward[2]*hints[9];
                double x = toward[0]*hints[10] + toward[1]*hints[11] + toward[2]*hints[12];
                double y = toward[0]*hints[13] + toward[1]*hints[14] + toward[2]*hints[15];
                if (z > 0 && x >= -z*hints[16] && x <= z*hints[17] && y <= z*hints[18] && y >= -z*hints[19])
                    score += .05;
                score += .02 * (v.forward[0]*hints[7] + v.forward[1]*hints[8] + v.forward[2]*hints[9]);
            } else if (Double.isFinite(hints[2])) {
                score += .02 * (v.forward[0]*hints[2] + v.forward[1]*hints[3]);
            }
            v.sector.score = Math.max(v.sector.score, score);
        }
        ranked.sort(Comparator.comparingDouble((Sector s) -> s.score).reversed());
        return ranked;
    }

    private Pack pack(Sector s) throws Exception {
        Pack pack = cache.get(s.file);
        if (pack != null) return pack;
        byte[] bytes = load(s.file);
        if (bytes.length != s.count * (12 + DIM) || !sha(bytes).equals(s.sha))
            throw new IllegalArgumentException("Paquete incompleto: " + s.id);
        ByteBuffer data = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
        float[] xyz = new float[s.count * 3];
        float[] desc = new float[s.count * DIM];
        for (int i = 0; i < s.count; i++) {
            for (int j = 0; j < 3; j++) xyz[i*3+j] = data.getFloat();
            for (int j = 0; j < DIM; j++) desc[i*DIM+j] = data.get() / 127f;
            normalize(desc, i*DIM, DIM);
        }
        FloatBuffer columns = ByteBuffer.allocateDirect(s.count * DIM * 4).order(ByteOrder.nativeOrder()).asFloatBuffer();
        for (int j = 0; j < DIM; j++)
            for (int i = 0; i < s.count; i++) columns.put(desc[i*DIM+j]);
        columns.flip();
        pack = new Pack(xyz, OnnxTensor.createTensor(ort, columns, new long[]{DIM, s.count}));
        if (cache.size() >= 2) {
            String old = cache.keySet().iterator().next();
            cache.remove(old).close();
        }
        cache.put(s.file, pack);
        return pack;
    }

    private static void addUnique(Map<Integer, DMatch> matches, DMatch candidate) {
        DMatch previous = matches.get(candidate.trainIdx);
        if (previous == null || previous.distance > candidate.distance) matches.put(candidate.trainIdx, candidate);
    }

    // Unit descriptors: this is the L2 distance between two of them, from their dot product.
    private static float apart(float similarity) {
        return (float) Math.sqrt(Math.max(0f, 2f - 2f * similarity));
    }

    private static boolean sameSpot(float[] xyz, int a, int b) {
        float x = xyz[a*3] - xyz[b*3], y = xyz[a*3+1] - xyz[b*3+1], z = xyz[a*3+2] - xyz[b*3+2];
        return x*x + y*y + z*z <= SAME_SPOT * SAME_SPOT;
    }

    private Matches match(float[] query, Pack pack) throws Exception {
        Map<Integer, DMatch> strict = new LinkedHashMap<>(), recovery = new LinkedHashMap<>();
        int total = query.length / DIM;
        for (int start = 0; start < total; start += CHUNK) {
            int rows = Math.min(CHUNK, total - start);
            chunk.clear();
            chunk.put(query, start * DIM, rows * DIM);
            chunk.flip();
            try (OnnxTensor block = OnnxTensor.createTensor(ort, chunk, new long[]{rows, DIM})) {
                Map<String, OnnxTensor> inputs = new LinkedHashMap<>();
                inputs.put("consulta", block);
                inputs.put("mapa", pack.desc);
                try (OrtSession.Result values = pairing.run(inputs)) {
                    FloatBuffer best = ((OnnxTensor) values.get("mejores").get()).getFloatBuffer();
                    LongBuffer index = ((OnnxTensor) values.get("indices").get()).getLongBuffer();
                    for (int i = 0; i < rows; i++) {
                        int row = i * NEIGHBOURS, point = (int) index.get(row), other = 1;
                        // The last neighbour read stands in when all of them are the same spot.
                        while (other < NEIGHBOURS - 1 && sameSpot(pack.xyz, point, (int) index.get(row + other))) other++;
                        float first = apart(best.get(row)), second = apart(best.get(row + other));
                        DMatch nearest = new DMatch(start + i, point, first);
                        if (first < .83f * second && first < .91f) addUnique(strict, nearest);
                        if (first < .90f * second && first < .99f) addUnique(recovery, nearest);
                    }
                }
            }
        }
        return new Matches(new ArrayList<>(strict.values()), new ArrayList<>(recovery.values()));
    }

    private static double area(List<Point> pixels, Mats mats) {
        // OpenCV's Java 4.x convexHull accepts integer Point matrices.
        org.opencv.core.MatOfPoint points = mats.add(new org.opencv.core.MatOfPoint(pixels.toArray(new Point[0])));
        MatOfInt indices = mats.add(new MatOfInt());
        Imgproc.convexHull(points, indices);
        Point[] hull = Arrays.stream(indices.toArray()).mapToObj(pixels::get).toArray(Point[]::new);
        return Imgproc.contourArea(mats.add(new org.opencv.core.MatOfPoint(hull)));
    }

    private Pose verify(Sector s, Features f, Pack pack, List<DMatch> pairs, Mat K) {
        if (pairs.size() < 24) return null;
        Point[] xy = new Point[pairs.size()];
        Point3[] xyz = new Point3[pairs.size()];
        for (int i = 0; i < pairs.size(); i++) {
            DMatch p = pairs.get(i);
            xy[i] = f.xy[p.queryIdx];
            int index = p.trainIdx * 3;
            xyz[i] = new Point3(pack.xyz[index], pack.xyz[index+1], pack.xyz[index+2]);
        }
        try (Mats mats = new Mats()) {
            MatOfPoint3f world = mats.add(new MatOfPoint3f(xyz));
            MatOfPoint2f pixels = mats.add(new MatOfPoint2f(xy));
            MatOfDouble distortion = mats.add(new MatOfDouble());
            Mat r = mats.add(new Mat()), t = mats.add(new Mat()), inliers = mats.add(new Mat());
            if (!Calib3d.solvePnPRansac(world, pixels, K, distortion, r, t, false, 1000, 3f, .999, inliers,
                                      Calib3d.SOLVEPNP_EPNP) || inliers.rows() < 24)
                return null;
            int[] selected = new int[inliers.rows()];
            inliers.get(0, 0, selected);
            Point[] px = Arrays.stream(selected).mapToObj(i -> xy[i]).toArray(Point[]::new);
            Point3[] wx = Arrays.stream(selected).mapToObj(i -> xyz[i]).toArray(Point3[]::new);
            Calib3d.solvePnPRefineLM(mats.add(new MatOfPoint3f(wx)), mats.add(new MatOfPoint2f(px)), K, distortion, r, t);
            Mat rot = mats.add(new Mat());
            Calib3d.Rodrigues(r, rot);
            double[] R = new double[9], T = new double[3];
            rot.get(0, 0, R); t.get(0, 0, T);
            MatOfPoint2f estimated = mats.add(new MatOfPoint2f());
            Calib3d.projectPoints(world, r, t, K, distortion, estimated);
            Point[] projected = estimated.toArray();
            List<Point> used = new ArrayList<>();
            List<Double> error = new ArrayList<>();
            List<Point3> kept = new ArrayList<>();
            double[] low = {1e10, 1e10, 1e10}, high = {-1e10, -1e10, -1e10};
            for (int i = 0; i < xy.length; i++) {
                Point3 p = xyz[i];
                double z = p.x*R[6] + p.y*R[7] + p.z*R[8] + T[2];
                double e = Math.hypot(xy[i].x - projected[i].x, xy[i].y - projected[i].y);
                if (!(z > 0 && e <= 3)) continue;
                used.add(xy[i]);
                kept.add(p);
                error.add(e);
                double[] coords = {p.x, p.y, p.z};
                for (int j = 0; j < 3; j++) {
                    low[j] = Math.min(low[j], coords[j]);
                    high[j] = Math.max(high[j], coords[j]);
                }
            }
            if (used.size() < 24 || used.size() < .25 * pairs.size()) return null;
            double extent = Math.max(high[0]-low[0], Math.max(high[1]-low[1], high[2]-low[2]));
            double coverage = area(used, mats) / (W*H);
            double[] center = new double[3];
            for (int i = 0; i < 3; i++) center[i] = -(R[i]*T[0] + R[3+i]*T[1] + R[6+i]*T[2]);
            if (extent < 2 || coverage < .025 || distance(center, s.center) > 45) return null;
            Pose p = new Pose();
            p.sector = s;
            p.matrix = new double[]{R[0], R[1], R[2], T[0], R[3], R[4], R[5], T[1], R[6], R[7], R[8], T[2], 0, 0, 0, 1};
            p.center = center;
            p.inliers = used.size();
            p.pairs = pairs.size();
            p.coverage = coverage;
            p.support = support(used, kept, K);
            Collections.sort(error);
            p.median = (error.get(error.size()/2) + error.get((error.size()-1)/2)) / 2;
            return p;
        }
    }

    // Evenly spread inliers as ray x, ray y, X, Y, Z. The app solves one campus pose over several pictures with them.
    private static double[] support(List<Point> pixels, List<Point3> points, Mat K) {
        double fx = K.get(0, 0)[0], cx = K.get(0, 2)[0], fy = K.get(1, 1)[0], cy = K.get(1, 2)[0];
        int n = Math.min(SUPPORT, pixels.size());
        double[] values = new double[n * 5];
        for (int i = 0; i < n; i++) {
            int k = i * (pixels.size() - 1) / Math.max(1, n - 1);
            values[i*5] = (pixels.get(k).x - cx) / fx;
            values[i*5+1] = (pixels.get(k).y - cy) / fy;
            values[i*5+2] = points.get(k).x;
            values[i*5+3] = points.get(k).y;
            values[i*5+4] = points.get(k).z;
        }
        return values;
    }

    private static double distance(double[] a, double[] b) {
        return Math.sqrt(Math.pow(a[0]-b[0], 2) + Math.pow(a[1]-b[1], 2) + Math.pow(a[2]-b[2], 2));
    }

    private static double angle(Pose a, Pose b) {
        double trace = 0;
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 3; j++) trace += a.matrix[i*4+j] * b.matrix[i*4+j];
        return Math.acos(Math.max(-1, Math.min(1, (trace-1)/2)));
    }

    private static double ms() { return System.nanoTime() / 1_000_000.; }

    private static byte[] brightSceneLut() {
        byte[] lut = new byte[256];
        for (int i = 0; i < lut.length; i++) lut[i] = (byte) Math.round(255 * Math.pow(i / 255., 1.35));
        return lut;
    }

    private byte[] prepareImage(byte[] image, int profile, int x, int y, int width, int height) {
        if (profile == 0) return image;
        System.arraycopy(image, 0, enhanced, 0, image.length);
        if (profile == 1) {
            for (int row = y; row < y + height; row++)
                for (int i = row * W + x; i < row * W + x + width; i++)
                    enhanced[i] = BRIGHT_SCENE_LUT[image[i] & 255];
        } else if (profile == 2) {
            if (contrast == null) contrast = Imgproc.createCLAHE(2., new org.opencv.core.Size(8, 8));
            try (Mats mats = new Mats()) {
                Mat src = mats.add(new Mat(H, W, CvType.CV_8UC1));
                Mat dst = mats.add(new Mat(H, W, CvType.CV_8UC1));
                src.put(0, 0, image);
                dst.put(0, 0, image);
                Mat source = mats.add(src.submat(y, y + height, x, x + width));
                Mat target = mats.add(dst.submat(y, y + height, x, x + width));
                contrast.apply(source, target);
                dst.get(0, 0, enhanced);
            }
        }
        return enhanced;
    }

    public String solve(byte[] image, float[] k, double[] hints, int profile, int x, int y, int width, int height) {
        try {
            double start = ms();
            initialize();
            double initialized = ms();
            Features features = extract(prepareImage(image, profile, x, y, width, height), x, y, width, height);
            double inferred = ms();
            List<Sector> ranked = rank(features.desc, hints);
            double retrieved = ms();
            double load = initialized-start, match = 0, pose = 0;
            List<Pose> found = new ArrayList<>();
            List<Pose> recovery = new ArrayList<>();
            try (Mats mats = new Mats()) {
                Mat K = mats.add(Mat.eye(3, 3, CvType.CV_64F));
                K.put(0, 0, k[0], 0., k[2], 0., k[1], k[3], 0., 0., 1.);
                int tested = 0;
                for (Sector s : ranked) {
                    if (features.xy.length < 24) break;
                    double a = ms();
                    Pack pack = pack(s);
                    double b = ms();
                    Matches pairs = match(features.desc, pack);
                    double c = ms();
                    Pose p = verify(s, features, pack, pairs.strict, K);
                    if (p == null && found.isEmpty() && pairs.recovery.size() > pairs.strict.size()) {
                        Pose alternate = verify(s, features, pack, pairs.recovery, K);
                        if (alternate != null) {
                            alternate.method = "emparejamiento ampliado";
                            recovery.add(alternate);
                        }
                    }
                    double d = ms();
                    load += b-a;
                    match += c-b;
                    pose += d-c;
                    tested++;
                    if (p != null) found.add(p);
                    if (!found.isEmpty() && found.get(0).inliers >= 48 && tested >= 2) break;
                }
                if (found.isEmpty() && lateralTeologia != null && features.xy.length >= 24 &&
                    ranked.stream().limit(2).anyMatch(s -> s.id.equals("Teologia"))) {
                    double a = ms();
                    Pack pack = pack(lateralTeologia);
                    double b = ms();
                    Matches pairs = match(features.desc, pack);
                    double c = ms();
                    Pose side = verify(lateralTeologia, features, pack, pairs.strict, K);
                    if (side == null) side = verify(lateralTeologia, features, pack, pairs.recovery, K);
                    if (side != null) {
                        side.method = "lateral de Teología";
                        found.addAll(recovery);
                        found.add(side);
                    }
                    load += b-a;
                    match += c-b;
                    pose += ms()-c;
                }
                if (found.isEmpty()) found.addAll(recovery);
            }
            JSONObject obj = new JSONObject();
            obj.put("accepted", false).put("candidate", ranked.isEmpty() ? "" : ranked.get(0).id)
                .put("reason", "Soporte geométrico insuficiente").put("confidence", 0)
                .put("load_ms", load).put("extract_ms", inferred-initialized).put("retrieval_ms", retrieved-inferred)
                .put("match_ms", match).put("pose_ms", pose).put("total_ms", ms()-start);
            if (found.isEmpty()) return obj.toString();
            found.sort(Comparator.comparingInt((Pose p) -> p.inliers).reversed());
            Pose best = found.get(0);
            obj.put("candidate", best.sector.id).put("method", best.method)
                .put("fallback", profile != 0 || !best.method.equals("general"))
                .put("confidence", Math.min(1., best.inliers/60.) * best.inliers/best.pairs)
                .put("inliers", best.inliers).put("pairs", best.pairs).put("coverage", best.coverage)
                .put("reprojection_px", best.median);
            for (Pose p : found.subList(1, found.size()))
                if (p.inliers >= .72*best.inliers && (distance(p.center, best.center) > 1 || angle(p, best) > .14))
                    return obj.put("reason", "Poses candidatas incompatibles").toString();
            return obj.put("accepted", true).put("reason", "").put("T_camera_map_row_major", new JSONArray(best.matrix))
                .put("focal_px", k[0]).put("support", new JSONArray(best.support)).toString();
        } catch (Exception | LinkageError failure) {
            android.util.Log.e("AncoRA Offline", "Localización", failure);
            return "{\"accepted\":false,\"engine_error\":true,\"reason\":\"Error del motor de localización: revisar Logcat\"}";
        }
    }

    @Override public void close() throws Exception {
        enableHeading(false);
        for (Pack p : cache.values()) p.close();
        cache.clear();
        if (contrast != null) contrast.collectGarbage();
        if (extractor != null) extractor.close();
        if (pairing != null) pairing.close();
    }
}
