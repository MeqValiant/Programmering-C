import processing.net.*;

Client sphero;
String status = "Waiting for sensors...";
float ax, ay, az, pitch, roll, yaw, posX, posY;
int collisions = 0;
int freefalls = 0;

void setup() {
  size(850, 480);
  textSize(22);
  sphero = new Client(this, "127.0.0.1", 5000);
}

void draw() {
  background(18, 25, 40);
  textSize(22);
  while (sphero != null && sphero.available() > 0) {
    String line = sphero.readStringUntil('\n');
    if (line == null) break;
    line = trim(line);
    if (line.startsWith("SENSOR,")) {
      String[] v = split(line, ',');
      if (v.length == 9) {
        try {
          ax = Float.parseFloat(v[1]);
          ay = Float.parseFloat(v[2]);
          az = Float.parseFloat(v[3]);
          pitch = Float.parseFloat(v[4]);
          roll = Float.parseFloat(v[5]);
          yaw = Float.parseFloat(v[6]);
          posX = Float.parseFloat(v[7]);
          posY = Float.parseFloat(v[8]);
          status = "Receiving sensor data";
        } catch (NumberFormatException e) {
          status = "Invalid sensor data";
        }
      }
    } else if (line.equals("COLLISION")) {
      collisions++;
      status = "COLLISION!";
    } else if (line.equals("FREEFALL")) {
      freefalls++;
      status = "FREEFALL!";
    } else if (line.startsWith("ERROR,")) {
      status = line;
    }
  }
  fill(100, 235, 190);
  text("SPHERO SENSOR TEST", 30, 50);
  fill(255);
  text("Status: " + status, 30, 100);
  text("Acceleration (g): " + nf(ax, 1, 2) + " / " + nf(ay, 1, 2) + " / " + nf(az, 1, 2), 30, 155);
  text("Orientation: " + nf(pitch, 1, 1) + " / " + nf(roll, 1, 1) + " / " + nf(yaw, 1, 1), 30, 205);
  text("Position (cm): " + nf(posX, 1, 1) + " / " + nf(posY, 1, 1), 30, 255);
  text("Collisions: " + collisions + "   Freefalls: " + freefalls, 30, 305);
  fill(175);
  textSize(16);
  text("Arrow keys = roll | Space = stop | C = test collision | Move or gently tap Sphero to test", 30, 390);
}

void keyPressed() {
  if (sphero == null || !sphero.active()) return;
  if (key == ' ') {
    sphero.write("STOP\n");
  } else if (key == 'c' || key == 'C') {
    sphero.write("TEST_COLLISION\n");
  } else if (key == CODED) {
    if (keyCode == UP) sphero.write("ROLL,0,60,0.5\n");
    if (keyCode == RIGHT) sphero.write("ROLL,90,60,0.5\n");
    if (keyCode == DOWN) sphero.write("ROLL,180,60,0.5\n");
    if (keyCode == LEFT) sphero.write("ROLL,270,60,0.5\n");
  }
}

void dispose() {
  if (sphero != null) {
    if (sphero.active()) sphero.write("STOP\n");
    sphero.stop();
  }
}
