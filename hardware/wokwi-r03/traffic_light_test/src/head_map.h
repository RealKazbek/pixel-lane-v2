#pragma once

// Channel order and bit indexes are taken from ../head_pinout.csv.
struct HeadChannel { const char *id; uint8_t bit; char color; };
static const HeadChannel HEAD_CHANNELS[] = {
  {"J01A",0,'R'},{"J01A",1,'Y'},{"J01A",2,'G'},
  {"J01B",3,'R'},{"J01B",4,'Y'},{"J01B",5,'G'},
  {"J02A",6,'R'},{"J02A",7,'Y'},{"J02A",8,'G'},
  {"J02B",9,'R'},{"J02B",10,'Y'},{"J02B",11,'G'},
  {"J03A",12,'R'},{"J03A",13,'Y'},{"J03A",14,'G'},
  {"J03B",15,'R'},{"J03B",16,'Y'},{"J03B",17,'G'},
  {"J04A",18,'R'},{"J04A",19,'Y'},{"J04A",20,'G'},
  {"J04B",24,'R'},{"J04B",25,'Y'},{"J04B",26,'G'},
  {"J05A",27,'R'},{"J05A",28,'Y'},{"J05A",29,'G'},
  {"J05B",30,'R'},{"J05B",31,'Y'},{"J05B",32,'G'},
  {"J06A",33,'R'},{"J06A",34,'Y'},{"J06A",35,'G'},
  {"J06B",36,'R'},{"J06B",37,'Y'},{"J06B",38,'G'},
  {"J07A",39,'R'},{"J07A",40,'Y'},{"J07A",41,'G'},
  {"J07B",42,'R'},{"J07B",43,'Y'},{"J07B",44,'G'},
};

