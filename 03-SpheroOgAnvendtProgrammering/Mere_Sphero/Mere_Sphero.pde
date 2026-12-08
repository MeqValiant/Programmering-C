import processing.net.*;

Client sphero;
float ax, ay, az;
int collisions = 0;

void setup() {
  size(500, 250);
  textSize(20);
  sphero = new Client(this, "127.0.0.1", 5000);
}

void draw() {
  readMessages();
  background(30);
  fill(255);
  text("ax: " + nf(ax, 1, 2), 30, 60);
  text("ay: " + nf(ay, 1, 2), 30, 100);
  text("az: " + nf(az, 1, 2), 30, 140);
  text("Sammenstød: " + collisions, 30, 200);
}

void readMessages() {
  while (sphero.available() > 0) {
    String line = sphero.readStringUntil('\n');
    if (line == null) return;
    line = trim(line);

    if (line.startsWith("SENSOR,")) {
      String[] v = split(line, ',');
      if (v.length == 9) {
        ax = float(v[1]);
        ay = float(v[2]);
        az = float(v[3]);
      }
    } else if (line.equals("COLLISION")) {
      collisions++;
    }
  }
}
