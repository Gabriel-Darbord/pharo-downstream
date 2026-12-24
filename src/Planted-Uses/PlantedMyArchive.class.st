"
I use what I inherit from a class that the planted change writes again. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedMyArchive new limit
```
"
Class {
	#name : 'PlantedMyArchive',
	#superclass : 'PlantedArchive',
	#category : 'Planted-Uses',
	#package : 'Planted-Uses'
}

{ #category : 'printing' }
PlantedMyArchive >> archiveHeader [

	^ 'My archiveHeader'
]

{ #category : 'printing' }
PlantedMyArchive >> exportOn: aStream [

	aStream
		nextPutAll: 'my archive';
		cr.
	#( 'one' 'two' 'three' ) do: [ :each |
			aStream
				nextPutAll: each;
				cr ].
	aStream
		nextPutAll: 'end of the archive';
		cr
]

{ #category : 'accessing' }
PlantedMyArchive >> folder [

	^ folder
]

{ #category : 'accessing' }
PlantedMyArchive >> hooks [

	^ super hooks
]

{ #category : 'accessing' }
PlantedMyArchive >> isDusty [

	^ self dusty isEmpty
]

{ #category : 'accessing' }
PlantedMyArchive >> limit [

	^ Limit
]
