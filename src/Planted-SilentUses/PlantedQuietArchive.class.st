"
I inherit from a class that the planted change writes again, and use only what stays. The tool must say nothing about me.

```smalltalk
PlantedQuietArchive new kept
```
"
Class {
	#name : 'PlantedQuietArchive',
	#superclass : 'PlantedArchive',
	#category : 'Planted-SilentUses',
	#package : 'Planted-SilentUses'
}

{ #category : 'printing' }
PlantedQuietArchive >> archiveFooter [

	^ super archiveFooter , '.'
]

{ #category : 'accessing' }
PlantedQuietArchive >> dusty [

	^ 'a little dust'
]

{ #category : 'printing' }
PlantedQuietArchive >> exportOn: aStream [

	aStream nextPutAll: 'quiet '.
	super exportOn: aStream
]

{ #category : 'accessing' }
PlantedQuietArchive >> isDusty [

	^ self dusty isEmpty
]

{ #category : 'accessing' }
PlantedQuietArchive >> kept [

	^ Kept
]

{ #category : 'accessing' }
PlantedQuietArchive >> place [

	^ place
]
