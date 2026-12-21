import java.io.*;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;

/** Real SequenceFile writer and one native-HDFS read benchmark for all storage formats.
 *  build <seqlist.tsv> <dataDir> <hdfsDir> <indexOut.tsv>
 *  bench <plan.tsv> <out.tsv> <passes>      (pass 0 is a discarded warm-up) */
public class FormatBench {
  static final long BLOCK = 1 << 20;
  static Configuration conf = new Configuration();

  static void build(String[] a) throws Exception {
    FileSystem fs = FileSystem.get(conf);
    Map<String, List<String>> by = new LinkedHashMap<>();
    for (String l : Files.readAllLines(Paths.get(a[1]))) {
      String[] p = l.split("\t"); by.computeIfAbsent(p[0], k -> new ArrayList<>()).add(p[1]);
    }
    try (PrintWriter out = new PrintWriter(a[4])) {
      for (var e : by.entrySet()) {
        Path path = new Path(a[3], e.getKey() + ".seq");
        long t0 = System.nanoTime();
        try (SequenceFile.Writer w = SequenceFile.createWriter(conf, SequenceFile.Writer.file(path),
            SequenceFile.Writer.keyClass(Text.class), SequenceFile.Writer.valueClass(BytesWritable.class),
            SequenceFile.Writer.blockSize(BLOCK), SequenceFile.Writer.replication((short) 1),
            SequenceFile.Writer.compression(SequenceFile.CompressionType.NONE))) {
          for (String rel : e.getValue()) {
            long pos = w.getLength();
            w.append(new Text(rel), new BytesWritable(Files.readAllBytes(Paths.get(a[2], rel))));
            out.println(rel + "\t" + path.toUri().getPath() + "\t" + pos + "\t" + (w.getLength() - pos));
          }
        }
        System.out.printf("seqfile %s: %d files %.1fs%n", e.getKey(), e.getValue().size(), (System.nanoTime() - t0) / 1e9);
      }
    }
  }

  /** plan line: method, job, kind(file|range|seek|scan), container, then "offset:length" or rel names */
  static long run(FileSystem fs, Map<String, FileSystem> hars, String[] p) throws Exception {
    long bytes = 0;
    switch (p[2]) {
      case "file": {                                    // one HDFS/HAR file per small file
        FileSystem f = fs;
        if (p[3].startsWith("har:")) {
          String root = p[3].substring(0, p[3].indexOf(".har") + 4);
          f = hars.get(root);
          if (f == null) { f = FileSystem.get(new URI(root), conf); hars.put(root, f); }
        }
        byte[] b = new byte[Integer.parseInt(p[4])];
        try (FSDataInputStream in = f.open(new Path(p[3]))) { in.readFully(0, b); }
        return b.length; }
      case "range": {                                   // exact requested ranges of a container
        try (FSDataInputStream in = fs.open(new Path(p[3]))) {
          for (int i = 4; i < p.length; i++) {
            String[] r = p[i].split(":"); byte[] b = new byte[Integer.parseInt(r[1])];
            in.readFully(Long.parseLong(r[0]), b); bytes += b.length;
          } }
        return bytes; }
      case "seek": {                                    // SequenceFile with an external position index
        Text k = new Text(); BytesWritable v = new BytesWritable();
        try (SequenceFile.Reader r = new SequenceFile.Reader(conf, SequenceFile.Reader.file(new Path(p[3])))) {
          for (int i = 4; i < p.length; i++) {
            String[] q = p[i].split(":"); r.seek(Long.parseLong(q[0]));
            if (!r.next(k, v) || !k.toString().equals(q[1])) throw new IOException("wrong record " + p[i]);
            bytes += v.getLength();
          } }
        return bytes; }
      case "scan": {                                    // plain SequenceFile: scan until all keys are found
        Set<String> want = new HashSet<>(Arrays.asList(p).subList(4, p.length));
        Text k = new Text(); BytesWritable v = new BytesWritable();
        try (SequenceFile.Reader r = new SequenceFile.Reader(conf, SequenceFile.Reader.file(new Path(p[3])))) {
          while (!want.isEmpty() && r.next(k))
            if (want.remove(k.toString())) { r.getCurrentValue(v); bytes += v.getLength(); }
        }
        if (!want.isEmpty()) throw new IOException("missing keys");
        return bytes; }
    }
    throw new IOException("kind " + p[2]);
  }

  static void bench(String[] a) throws Exception {
    FileSystem fs = FileSystem.get(conf);
    Map<String, FileSystem> hars = new HashMap<>();
    Map<String, TreeMap<Integer, List<String[]>>> plan = new LinkedHashMap<>();
    for (String l : Files.readAllLines(Paths.get(a[1]))) {
      String[] p = l.split("\t");
      plan.computeIfAbsent(p[0], k -> new TreeMap<>()).computeIfAbsent(Integer.parseInt(p[1]), k -> new ArrayList<>()).add(p);
    }
    int passes = Integer.parseInt(a[3]);
    try (PrintWriter out = new PrintWriter(a[2])) {
      for (int pass = 0; pass <= passes; pass++)        // methods interleaved, so drift hits all equally
        for (var m : plan.entrySet())
          for (var j : m.getValue().entrySet()) {
            long t0 = System.nanoTime(), b = 0;
            for (String[] p : j.getValue()) b += run(fs, hars, p);
            double ms = (System.nanoTime() - t0) / 1e6;
            if (pass > 0) out.println(m.getKey() + "\t" + pass + "\t" + j.getKey() + "\t" + ms + "\t" + b);
          }
    }
  }
  public static void main(String[] a) throws Exception { if (a[0].equals("build")) build(a); else bench(a); }
}
