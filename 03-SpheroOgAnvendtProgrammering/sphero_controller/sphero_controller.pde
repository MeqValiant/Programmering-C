import processing.net.*;

Client sphero;

void setup() {
  size(400, 200);
  sphero = new Client(this, "127.0.0.1", 5000);
}

void draw() {
  background(30);
  fill(255);
  text("W = frem   Mellemrum = stop", 20, 100);
}

void keyPressed() {
  if (key == 'w') {
    sphero.write("ROLL,0,60,1\n");
  }
  if (key == ' ') {
    sphero.write("STOP\n");
  }
}
