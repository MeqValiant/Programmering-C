import processing.net.*;

Client sphero;
int speed = 60;


void setup() {
  size(400, 200);
  sphero = new Client(this, "127.0.0.1", 5000);
}

void draw() {
  background(30);
  fill(255);
  text("W = frem A = Til Venstre D = Til Højre S = Tilbage Mellemrum = stop", 20, 100);
  text(speed,20,150);
}

void roll(int heading, int speed, float seconds) {
  String command = "ROLL," + heading + "," + speed + "," + seconds;
  sphero.write(command + "\n");
}

void stopRobot() {
  sphero.write("ROLL,0,0,0");
}

void keyPressed() {
  if (key == 'w') {
    roll(0,speed,1);
  }
  if (key == 'a') {
    roll(270,speed,1);
  }
  if (key == 'd') {
    roll(90,speed,1);
  }
  if (key == 's') {
    roll(180,speed,1);
  }
  if (key == ' ') {
    sphero.write("STOP\n");
  }
  if (key == '+' && speed<240) {
    speed = speed+10;
  } else
  if (key == '+' && speed==240) {
    speed = speed+15;
  }
  if (key == '-' && speed>0 && speed<255) {
    speed = speed-10;
  }
  if (key == '-' && speed==255) {
    speed = speed-15;
  }
  
}
