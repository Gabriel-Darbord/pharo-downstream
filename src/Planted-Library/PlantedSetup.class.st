"
I am a part of the planted library, which stands for Pharo when the tool is tested. The planted change removes my class method `#prepare`.

```smalltalk
PlantedSetup prepare
```
"
Class {
	#name : 'PlantedSetup',
	#superclass : 'Object',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'initialization' }
PlantedSetup class >> prepare [

	^ 'ready'
]
